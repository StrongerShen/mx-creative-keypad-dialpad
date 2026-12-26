#!/usr/bin/python3
import gi
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,Gdk,Gio,GLib
import json, threading, subprocess, shlex, copy, os
from pathlib import Path
from model import BIN,ROOT,CONFIG,COLORS,ACTIONS,ICONS,key,defaults,save,render,upload,validate

def box(vertical=False,gap=10,style=None):
    w=Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=gap)
    if style: w.add_css_class(style)
    return w

def label(text,style=None):
    w=Gtk.Label(label=text,xalign=0)
    if style: w.add_css_class(style)
    return w

def button(text,fn,style=None):
    w=Gtk.Button(label=text)
    if style:w.add_css_class(style)
    w.connect('clicked',lambda *_:fn())
    return w

def spacer():
    return Gtk.Box(hexpand=True)

def add(row,*widgets):
    for w in widgets:row.append(w)
    return row

def texture(data):
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(data))

class Editor(Gtk.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='MX Creative Keypad',default_width=952,default_height=740)
        css=Gtk.CssProvider()
        css.load_from_path(str(ROOT/'style.css'))
        Gtk.StyleContext.add_provider_for_display(self.get_display(),css,800)
        self.pages=json.loads(CONFIG.read_text()) if CONFIG.exists() else defaults()
        self.page=self.index=0
        self.running=self.busy=self.loading=self.closed=False
        self.monitor=None
        self.path=None
        self.dirty=False
        self.apps={a.get_id():a for a in Gio.AppInfo.get_all() if a.get_id() and a.should_show()}
        for page in self.pages:
            for k in page:
                if k['action']==1 and k['value'] and k['value'] not in self.apps:
                    a=Gio.DesktopAppInfo.new(k['value'])
                    if a:self.apps[a.get_id()]=a
        self.ids=['']+sorted(self.apps,key=lambda i:self.apps[i].get_display_name().casefold())
        shell=box(True,18,'shell')
        scroll=Gtk.ScrolledWindow()
        scroll.set_child(shell)
        self.set_child(scroll)
        self.device=label('檢查連線中','badge')
        self.mode=button('儲存並啟用',self.toggle,'primary')
        self.store=button('儲存',self.persist)
        add(shell,add(box(),label('MX Creative Keypad','title'),self.device,spacer(),self.store,self.mode))
        body=box(False,22)
        shell.append(body)
        left=box(True,16,'left')
        left.set_hexpand(True)
        left.set_halign(Gtk.Align.CENTER)
        self.page_title=label('','heading')
        self.plus=button('＋ 新增頁',self.more)
        self.remove=button('刪除此頁',self.delete)
        add(left,add(box(),self.page_title,spacer(),self.plus,self.remove))
        deck=box(True,12,'deck')
        grid=Gtk.Grid(column_spacing=10,row_spacing=10,halign=Gtk.Align.CENTER)
        self.buttons=[]
        for i in range(9):
            b=button('',lambda i=i:self.select(i),'tile')
            pic=Gtk.Picture(width_request=106,height_request=106,can_shrink=True)
            b.set_child(pic)
            grid.attach(b,i%3,i//3,1,1)
            self.buttons.append(b)
        self.counter=label('','counter')
        add(deck,grid,add(box(),button('‹   上一頁',lambda:self.turn(-1),'nav'),spacer(),self.counter,spacer(),button('下一頁   ›',lambda:self.turn(1),'nav')))
        self.hint=label('編輯中 · 按實體鍵可選取格子','muted')
        add(left,deck,self.hint)
        self.panel=panel=box(True,10,'panel')
        panel.set_size_request(320,-1)
        panel.set_hexpand(True)
        add(body,left,panel)
        self.heading=label('','heading')
        add(panel,add(box(),self.heading,spacer(),button('清空',self.clear)))
        self.name=Gtk.Entry(max_length=12,placeholder_text='可留白，只顯示圖示')
        self.icon=Gtk.DropDown.new_from_strings(ICONS)
        self.icon.set_hexpand(True)
        self.file=button('選擇圖片…',self.choose)
        add(panel,label('按鍵文字','field'),self.name,label('圖示','field'),add(box(),self.icon,self.file),label('底色','field'))
        self.swatches=[]
        row=box(False,6)
        for i,c in enumerate(COLORS):
            b=button('',lambda i=i:self.color(i),'swatch')
            b.add_css_class('c'+str(i))
            b.set_tooltip_text(c)
            row.append(b)
            self.swatches.append(b)
        self.action=Gtk.DropDown.new_from_strings(ACTIONS)
        self.value=Gtk.Entry()
        self.program=Gtk.DropDown.new_from_strings(['選擇程式…']+[self.apps[i].get_display_name()[:26] for i in self.ids[1:]])
        self.program.set_enable_search(True)
        self.help=label('','muted')
        self.help.set_wrap(True)
        self.help.set_max_width_chars(28)
        add(panel,row,Gtk.Separator(margin_top=10,margin_bottom=4),label('按下時','field'),self.action,self.program,self.value,self.help)
        for entry in (self.name,self.value):entry.connect('changed',self.change)
        for dd in (self.program,self.icon,self.action):dd.connect('notify::selected',self.change)
        self.status=label('先選取按鍵，再編輯右側設定。啟用後會更新實體 LCD。','status')
        self.status.set_wrap(True)
        self.status.set_max_width_chars(80)
        shell.append(self.status)
        self.connect('close-request',self.close_request)
        self.redraw()
        self.check()
        GLib.timeout_add_seconds(2,self.check)

    @property
    def current(self):return self.pages[self.page][self.index]

    def msg(self,s):self.status.set_text(s)

    def mark(self):
        self.dirty=True
        self.store.set_label('儲存 •')
        self.msg('尚未儲存 · 啟用後會更新實體按鍵')

    def preview(self,i):
        k=self.pages[self.page][i]
        b=self.buttons[i]
        try:data=render(**k)
        except Exception:
            data=render(**key('缺圖',0,3))
            self.msg('圖片無法讀取，請重新選擇')
        b.get_child().set_paintable(texture(data))
        b.set_tooltip_text(f"{i+1}  {k['name']} · {ACTIONS[k['action']]}")

    def redraw(self):
        self.page_title.set_text(f'第 {self.page+1} 頁')
        self.counter.set_text(f'{self.page+1}   /   {len(self.pages)}')
        self.remove.set_sensitive(len(self.pages)>1 and not self.running)
        for i in range(9):self.preview(i)
        self.select(self.index)

    def select(self,i):
        self.loading=True
        self.index=i
        for j,b in enumerate(self.buttons):
            (b.add_css_class if i==j else b.remove_css_class)('selected')
        self.heading.set_text(f'按鍵  {i+1:02d}')
        k=self.current
        self.name.set_text(k['name'])
        self.icon.set_selected(k['icon'])
        self.action.set_selected(k['action'])
        self.program.set_selected(self.ids.index(k['value']) if k['value'] in self.ids else 0)
        self.value.set_text(k['value'] if k['action'] in (2,3) else '')
        self.details()
        self.loading=False

    def details(self):
        k=self.current
        for i,b in enumerate(self.swatches):b.set_label('✓' if i==k['color'] else '')
        a=k['action']
        self.program.set_visible(a==1)
        self.value.set_visible(a in (2,3))
        self.value.set_placeholder_text('https://…' if a==2 else '例如 gnome-terminal')
        self.help.set_text(['只顯示圖示和文字','可搜尋已安裝的桌面程式','使用預設瀏覽器開啟','直接執行程式與參數，不解析 Shell 語法。請只使用信任的指令。','預設輸出音量降低 5%','切換預設輸出的靜音狀態','預設輸出音量提高 5%，上限 100%'][a])
        self.file.set_tooltip_text(k['image'] or 'PNG、JPEG、WebP')

    def change(self,widget,*args):
        if self.loading:return
        k=self.current
        a=self.action.get_selected()
        if a!=k['action']:
            self.loading=True
            self.value.set_text('')
            self.loading=False
        k.update(name=self.name.get_text(),icon=self.icon.get_selected(),action=a,
                 value=self.ids[self.program.get_selected()] if a==1 else self.value.get_text() if a in (2,3) else '')
        self.mark()
        self.details()
        self.preview(self.index)

    def color(self,i):
        self.current['color']=i
        self.change(None)

    def clear(self):
        self.pages[self.page][self.index]=key()
        self.mark()
        self.redraw()

    def choose(self):
        dialog=Gtk.FileDialog(title='選取按鍵圖片')
        f=Gtk.FileFilter()
        for mime in ('image/png','image/jpeg','image/webp'):f.add_mime_type(mime)
        dialog.set_default_filter(f)
        k=self.current
        def finish(d,result):
            try:path=d.open_finish(result).get_path()
            except GLib.Error:return
            try:
                if not path:raise ValueError()
                render(**key(icon=10,image=path))
            except Exception:
                self.msg('請選取可讀取的本機圖片')
                return
            k.update(image=path,icon=10)
            self.mark()
            self.redraw()
        dialog.open(self,None,finish)

    def more(self):
        self.pages.append([key() for _ in range(9)])
        self.page=len(self.pages)-1
        self.index=0
        self.mark()
        self.redraw()

    def ask(self,title,buttons,callback):
        dialog=Gtk.AlertDialog(message=title,buttons=buttons,cancel_button=0)
        dialog.choose(self,None,lambda d,r:callback(d.choose_finish(r)))

    def delete(self):
        page=self.page
        def finish(n):
            if n!=1:return
            self.pages.pop(page)
            self.page=min(self.page,len(self.pages)-1)
            self.mark()
            self.redraw()
        self.ask(f'刪除第 {page+1} 頁的九個按鍵設定？',['取消','刪除'],finish)

    def turn(self,delta):
        if self.busy or len(self.pages)<2:return
        self.page=(self.page+delta)%len(self.pages)
        self.redraw()
        if self.running:self.sync()

    def persist(self):
        try:save(self.pages)
        except OSError as e:
            self.msg(str(e))
            return False
        self.dirty=False
        self.store.set_label('儲存')
        self.msg('已儲存設定')
        return True

    def state(self,active):
        self.running=active
        self.panel.set_sensitive(not active)
        self.plus.set_sensitive(not active)
        self.remove.set_sensitive(not active and len(self.pages)>1)
        self.store.set_sensitive(not active)
        self.mode.set_label('停止並編輯' if active else '儲存並啟用')
        self.hint.set_text('執行中 · 請保持視窗開啟，可最小化' if active else '編輯中 · 按實體鍵可選取格子')

    def toggle(self):
        if self.running:
            self.state(False)
            self.msg('已停止執行，LCD 保留上次畫面')
            return
        if not self.path:
            self.msg('請先連接 Keypad，離線時仍可儲存設定')
            return
        try:
            for p,page in enumerate(self.pages):
                for i,k in enumerate(page):
                    validate(k)
                    if k['action']==1 and k['value'] not in self.apps:raise ValueError('請重新選取程式')
                    render(**k)
        except Exception as e:
            self.page,self.index=p,i
            self.redraw()
            self.msg(f'第 {p+1} 頁，按鍵 {i+1} · {e}')
            return
        if self.persist():
            self.state(True)
            self.sync()

    def sync(self):
        self.busy=True
        self.mode.set_sensitive(False)
        self.msg('正在更新九格 LCD…')
        keys=copy.deepcopy(self.pages[self.page])
        def finish(error):
            self.busy=False
            self.mode.set_sensitive(True)
            if error or not self.path:self.state(False)
            self.msg(error or ('LCD 已更新 · 按實體鍵執行動作，左右鍵翻頁' if self.running else '連線中斷，請重新啟用'))
        def work():
            try:upload(keys)
            except Exception as e:GLib.idle_add(finish,str(e))
            else:GLib.idle_add(finish,None)
        threading.Thread(target=work,daemon=True).start()

    def press(self,code):
        if self.busy or self.closed:return
        if code in (161,162):
            self.turn(-1 if code==161 else 1)
            return
        if not 0<=code<9:return
        self.select(code)
        if not self.running:
            self.msg(f'已選取實體按鍵 {code+1} · 編輯模式不執行動作')
            return
        k=self.current
        a,v=k['action'],k['value'].strip()
        try:
            if a==1:self.apps[v].launch([],None)
            elif a==2:Gio.AppInfo.launch_default_for_uri(v,None)
            elif a==3:GLib.spawn_async(shlex.split(v),flags=GLib.SpawnFlags.SEARCH_PATH)
            elif a>=4:
                args=[['set-volume','@DEFAULT_AUDIO_SINK@','5%-'],['set-mute','@DEFAULT_AUDIO_SINK@','toggle'],['set-volume','-l','1.0','@DEFAULT_AUDIO_SINK@','5%+']][a-4]
                subprocess.run(['wpctl',*args],check=True,timeout=2)
            self.msg(f"按鍵 {code+1} · {k['name']} · {ACTIONS[a]}")
        except Exception as e:self.msg(f'執行失敗 · {e}')

    def stop(self):
        if self.monitor and self.monitor.poll() is None:self.monitor.terminate()
        self.monitor=self.path=None

    def check(self):
        if self.closed:return False
        if self.monitor and self.monitor.poll() is None and Path(self.path).exists():return True
        if self.monitor:
            self.stop()
            self.state(False)
            self.msg('連線中斷，重新連接後請再次啟用')
        self.device.set_text('離線')
        self.device.remove_css_class('online')
        try:
            for node in Path('/sys/class/hidraw').glob('hidraw*'):
                if 'HID_ID=0003:0000046D:0000C354' not in (node/'device/uevent').read_text():continue
                path='/dev/'+node.name
                if not os.access(path,os.R_OK|os.W_OK):
                    self.device.set_text('無存取權')
                    continue
                proc=subprocess.Popen([BIN/'keypad-monitor','--json','--device',path],stdout=subprocess.PIPE,text=True)
                self.path,self.monitor=path,proc
                self.device.set_text('●  已連線')
                self.device.add_css_class('online')
                def read():
                    for line in proc.stdout:
                        ev=json.loads(line)
                        if ev['action']=='press':GLib.idle_add(self.receive,proc,ev['code'])
                    proc.wait()
                threading.Thread(target=read,daemon=True).start()
                break
        except OSError as e:self.msg(str(e))
        return True

    def receive(self,proc,code):
        if self.monitor is proc:self.press(code)

    def close_request(self,*_):
        if self.busy:return True
        if self.dirty:
            def finish(n):
                if n==1 or (n==2 and self.persist()):
                    self.dirty=False
                    self.close()
            self.ask('要儲存變更後再關閉嗎？',['取消','捨棄','儲存'],finish)
            return True
        self.closed=True
        self.stop()
        return False

if __name__=='__main__':
    app=Gtk.Application(application_id='io.local.MXKeypad')
    app.connect('activate',lambda a:(a.get_active_window() or Editor(a)).present())
    app.run()
