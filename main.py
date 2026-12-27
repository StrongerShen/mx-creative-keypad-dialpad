#!/usr/bin/python3
import gi, sys
from dialpad import Actions, Reader, DEFAULT, BUTTONS, TAPS, TURNS
from desktop import Desktop
gi.require_version('Gtk','4.0')
from gi.repository import Gtk,Gdk,Gio,GLib
import json, threading, subprocess, shlex, copy, os
from pathlib import Path
from model import BIN,ROOT,CONFIG,COLORS,ACTIONS,ICONS,key,defaults,save,render,upload,validate

VERSION='1.0.0'
COPYRIGHT='© 2026 Stronger Shen'
CREDIT_URL='https://mit.com.tw'
CREDIT='MIT - Made In Taiwan → Make Innovation Tech.'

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
        super().__init__(application=app,title='MX Creative Keypad & Dialpad',default_width=1020,default_height=795)
        css=Gtk.CssProvider()
        css.load_from_path(str(ROOT/'style.css'))
        Gtk.StyleContext.add_provider_for_display(self.get_display(),css,800)
        self.pages=json.loads(CONFIG.read_text()) if CONFIG.exists() else defaults()
        self.page=self.index=0
        self.running=self.busy=self.loading=self.closed=False
        self.background=False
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
        scroll=Gtk.ScrolledWindow(vexpand=True)
        scroll.set_child(shell)
        layout=box(True,0)
        layout.append(scroll)
        self.set_child(layout)
        self.device=label('Keypad','badge')
        self.dial_badge=label('Dialpad','badge')
        self.dial_file=CONFIG.with_name('dialpad.json')
        self.mapping=json.loads(self.dial_file.read_text()) if self.dial_file.exists() else copy.deepcopy(DEFAULT)
        self.reader=Reader(self.gesture,self.dial_lost)
        self.desktop=Desktop(self.desktop_status)
        self.actions=Actions(self.desktop,self.dial_page)
        self.mode=button('儲存並啟用',self.toggle,'primary')
        self.store=button('儲存',self.persist)
        add(shell,add(box(),label('MX Creative Keypad & Dialpad','title'),self.device,self.dial_badge,spacer(),self.store,self.mode))
        body=box(False,22)
        self.stack=Gtk.Stack()
        switch=Gtk.StackSwitcher(stack=self.stack,halign=Gtk.Align.CENTER)
        self.stack.add_titled(body,'keys','Keypad   ·   九宮格')
        self.stack.add_titled(self.dial_view(),'dial','Dialpad   ·   旋鈕與按鍵')
        add(shell,add(box(),switch,spacer(),self.permission),self.stack)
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
        self.enter=Gtk.CheckButton(label='貼上後按 Enter')
        self.enter.connect('toggled',self.change)
        self.value=Gtk.Entry()
        self.program=Gtk.DropDown.new_from_strings(['選擇程式…']+[self.apps[i].get_display_name()[:26] for i in self.ids[1:]])
        self.program.set_enable_search(True)
        self.help=label('','muted')
        self.help.set_wrap(True)
        self.help.set_max_width_chars(28)
        add(panel,row,Gtk.Separator(margin_top=10,margin_bottom=4),label('按下時','field'),self.action,self.enter,self.program,self.value,self.help)
        for entry in (self.name,self.value):entry.connect('changed',self.change)
        for dd in (self.program,self.icon,self.action):dd.connect('notify::selected',self.change)
        self.status_timer=None
        self.status=label('先選取按鍵，再編輯右側設定。啟用後會更新實體 LCD。','status')
        self.status.set_wrap(True)
        self.status.set_max_width_chars(80)
        footer=box(False,18,"footer")
        self.status.set_hexpand(True)
        credits=box(True,2)
        for text,style in [(f'v{VERSION}   ·   {COPYRIGHT}','version'),(CREDIT,'credit')]:
            item=label(text,style)
            if style=='credit':
                suffix=GLib.markup_escape_text(text.removeprefix('MIT'))
                item.set_markup(f'<a href="{CREDIT_URL}" title="{CREDIT_URL}"><b>MIT</b></a>{suffix}')
                item.add_css_class('credit-link')
            item.set_xalign(1)
            credits.append(item)
        add(footer,self.status,credits)
        layout.append(footer)
        self.connect('close-request',self.close_request)
        self.redraw()
        self.check()
        GLib.timeout_add_seconds(2,self.check)

    def dial_view(self):
        view=box(True,14,'panel')
        self.permission=button('授權桌面輸入',self.desktop.start)
        self.permission.set_tooltip_text('GNOME 會顯示「遠端桌面」以授權模擬鍵盤與指標。本程式不擷取畫面。系統允許時會記住授權，可隨時結束並忘記。')
        add(view,add(box(),label('旋鈕與按鍵','heading'),spacer()),
            label('捲動、瀏覽器導覽與切換程式需授權鍵盤及指標。音量與翻頁不需要授權。','muted'))
        self.matrix=grid=Gtk.Grid(column_spacing=18,row_spacing=12,hexpand=True)
        for col,text in enumerate(('操作方式','單按','大旋鈕','小滾輪')):
            grid.attach(label(text,'field'),col,0,1,1)
        for row,name in enumerate(['直接旋轉']+BUTTONS):
            grid.attach(label(name if not row else name+' 鍵','heading'),0,row+1,1,1)
            for col,group in enumerate(('tap','dial','wheel'),1):
                if row==0 and col==1:
                    grid.attach(label('—','muted'),col,1,1,1)
                    continue
                index=row-1 if col==1 else row
                choices=TAPS if col==1 else TURNS
                dd=Gtk.DropDown.new_from_strings(list(choices.values()))
                dd.set_hexpand(True)
                dd.set_selected(list(choices).index(self.mapping[group][index]))
                dd.connect('notify::selected',self.remap,group,index,list(choices))
                grid.attach(dd,col,row+1,1,1)
        self.feedback=label('等待操作','feedback')
        add(view,grid,Gtk.Separator(margin_top=6),
            label('按住任一鍵再旋轉，即執行該列的旋鈕動作。放開後不會再觸發單按。','muted'),
            self.feedback,label('啟用時由本程式接管 Dialpad。停止後恢復系統預設行為。','muted'))
        return view

    def remap(self,dropdown,_,group,index,choices):
        self.mapping[group][index]=choices[dropdown.get_selected()]
        self.mark()

    def desktop_status(self,text):
        print(text,flush=True)
        self.permission.set_label(('結束並忘記授權' if self.desktop.persistent else '結束桌面授權') if self.desktop.ready else '授權桌面輸入')
        self.msg(text)

    def dial_page(self,step):
        if not self.path:raise RuntimeError('Keypad 尚未連線')
        self.turn(step)

    def gesture(self,group,index,delta):
        action=self.mapping[group][index]
        if group=='tap':
            desc=BUTTONS[index]+' 鍵'
        else:
            desc=(BUTTONS[index-1]+' ＋ ' if index else '')
            desc+=('大旋鈕 '+('順時針' if delta>0 else '逆時針') if group=='dial'
                   else '小滾輪 '+('向上' if delta>0 else '向下'))
        text=desc+'   →   '+(TAPS if group=='tap' else TURNS)[action]
        self.feedback.set_text(text)
        if self.running and self.reader.grabbed:
            try:
                self.actions.run(action,delta)
                self.msg(text,temporary=True)
            except Exception as e:
                self.msg(str(e))

    def dial_lost(self):
        self.dial_badge.set_text('Dialpad 離線')
        self.dial_badge.remove_css_class('online')
        if self.running and not self.path and not self.background:self.state(False)
        self.msg('Dialpad 已斷線')

    def check_dial(self):
        if self.reader.fd is not None:return
        try:
            if self.reader.connect():
                if self.running:self.reader.grab(True)
                self.dial_badge.set_text('● Dialpad')
                self.dial_badge.add_css_class('online')
            else:self.dial_badge.set_text('Dialpad 離線')
        except OSError as e:
            self.reader.close()
            self.dial_badge.set_text('Dialpad 無法使用')
            self.msg(str(e))

    @property
    def current(self):return self.pages[self.page][self.index]

    def cancel_status_timer(self):
        if self.status_timer is not None:
            GLib.source_remove(self.status_timer)
            self.status_timer=None

    def msg(self,s,temporary=False):
        self.cancel_status_timer()
        self.status.set_text(s)
        if temporary:
            self.status_timer=GLib.timeout_add(3000,self.idle_status)

    def idle_status(self):
        self.status_timer=None
        mode='執行中' if self.running else ('尚未儲存' if self.dirty else '編輯中')
        self.status.set_text(f'{mode} · 第 {self.page+1} 頁')
        return False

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
        suffix=' + Enter' if k['action']==7 and k.get('enter') is True else ''
        b.set_tooltip_text(f"{i+1}  {k['name']} · {ACTIONS[k['action']]}{suffix}")

    def redraw(self):
        self.page_title.set_text(f'第 {self.page+1} 頁')
        self.counter.set_text(f'{self.page+1}   /   {len(self.pages)}')
        self.remove.set_sensitive(len(self.pages)>1 and not self.running)
        self.select(self.index)
        for i in range(9):self.preview(i)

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
        self.enter.set_active(k['action']==7 and k.get('enter') is True)
        self.program.set_selected(self.ids.index(k['value']) if k['value'] in self.ids else 0)
        self.value.set_text(k['value'] if k['action'] in (2,3) else '')
        self.details()
        self.loading=False
        self.msg(f"已選取第 {self.page+1} 頁 · 按鍵 {i+1} · {k['name'] or '未命名'}",temporary=True)

    def details(self):
        k=self.current
        for i,b in enumerate(self.swatches):b.set_label('✓' if i==k['color'] else '')
        a=k['action']
        self.enter.set_visible(a==7)
        self.program.set_visible(a==1)
        self.value.set_visible(a in (2,3))
        self.value.set_placeholder_text('https://…' if a==2 else '例如 gnome-terminal')
        self.help.set_text(['只顯示圖示和文字','可搜尋已安裝的桌面程式','使用預設瀏覽器開啟','直接執行程式與參數，不解析 Shell 語法。請只使用信任的指令。','預設輸出音量降低 5%','切換預設輸出的靜音狀態','預設輸出音量提高 5%，上限 100%',('貼上後會按 Enter，可能直接送出訊息。' if self.enter.get_active() else '只貼上文字，不按 Enter。')+'請先授權桌面輸入。'][a])
        self.file.set_tooltip_text(k['image'] or 'PNG、JPEG、WebP')

    def change(self,widget,*args):
        if self.loading:return
        k=self.current
        a=self.action.get_selected()
        if a!=k['action']:
            self.loading=True
            self.enter.set_active(False)
            self.value.set_text('')
            self.loading=False
        k.update(name=self.name.get_text(),icon=self.icon.get_selected(),action=a,
                 enter=a==7 and self.enter.get_active(),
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
        if self.running and self.path:self.sync()

    def persist(self):
        try:
            save(self.pages)
            tmp=self.dial_file.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.mapping,indent=2))
            tmp.replace(self.dial_file)
        except OSError as e:
            self.msg(str(e))
            return False
        self.dirty=False
        self.store.set_label('儲存')
        self.msg('已儲存設定')
        return True

    def state(self,active):
        try:self.reader.grab(active)
        except OSError as e:
            self.reader.close()
            self.msg('無法接管 Dialpad · '+str(e))
            if active:return False
        self.matrix.set_sensitive(not active)
        self.running=active
        self.panel.set_sensitive(not active)
        self.plus.set_sensitive(not active)
        self.remove.set_sensitive(not active and len(self.pages)>1)
        self.store.set_sensitive(not active)
        self.mode.set_label('停止並編輯' if active else '儲存並啟用')
        self.hint.set_text(('執行中 · 關閉視窗後會在背景繼續執行' if self.background else '執行中 · 請保持視窗開啟，可最小化') if active else '編輯中 · 按實體鍵可選取格子')

        return True

    def toggle(self, auto=False):
        if self.running:
            self.state(False)
            self.msg('已停止執行，LCD 保留上次畫面')
            return
        if not auto and not self.path and self.reader.fd is None:
            self.msg('請先連接 Keypad 或 Dialpad，離線時仍可儲存設定')
            return
        try:
            for p,page in enumerate(self.pages if (self.path or auto) else []):
                for i,k in enumerate(page):
                    validate(k)
                    if k['action']==1 and k['value'] not in self.apps:raise ValueError('請重新選取程式')
                    render(**k)
        except Exception as e:
            self.page,self.index=p,i
            self.redraw()
            self.msg(f'第 {p+1} 頁，按鍵 {i+1} · {e}')
            return
        if (auto or self.persist()) and self.state(True):
            if self.path:self.sync()
            else:self.msg('Dialpad 已啟用' if self.reader.fd is not None else '等待裝置連接')

    def sync(self):
        self.busy=True
        self.mode.set_sensitive(False)
        self.msg('正在更新九格 LCD…')
        keys=copy.deepcopy(self.pages[self.page])
        def finish(error):
            self.busy=False
            self.mode.set_sensitive(True)
            if (error and self.path) or (not self.path and self.reader.fd is None and not self.background):self.state(False)
            self.msg(error or ('LCD 已更新 · 按實體鍵執行動作，左右鍵翻頁' if self.running and self.path else 'Keypad 連線中斷'))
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
            self.msg(f'已選取實體按鍵 {code+1} · 編輯模式不執行動作',temporary=True)
            return
        k=self.current
        a,v=k['action'],k['value'].strip()
        try:
            if a==1:self.apps[v].launch([],None)
            elif a==2:Gio.AppInfo.launch_default_for_uri(v,None)
            elif a==3:GLib.spawn_async(shlex.split(v),flags=GLib.SpawnFlags.SEARCH_PATH)
            elif a==7:self.desktop.type_text(k['name'],enter=k.get('enter') is True)
            elif a>=4:
                args=[['set-volume','@DEFAULT_AUDIO_SINK@','5%-'],['set-mute','@DEFAULT_AUDIO_SINK@','toggle'],['set-volume','-l','1.0','@DEFAULT_AUDIO_SINK@','5%+']][a-4]
                subprocess.run(['wpctl',*args],check=True,timeout=2)
            self.msg(f"已操作按鍵 {code+1} · {k['name']} · {ACTIONS[a]}",temporary=True)
        except Exception as e:self.msg(f'執行失敗 · {e}')

    def stop(self):
        if self.monitor and self.monitor.poll() is None:self.monitor.terminate()
        self.monitor=self.path=None

    def check(self):
        if self.closed:return False
        self.check_dial()
        if self.monitor and self.monitor.poll() is None and Path(self.path).exists():return True
        if self.monitor:
            self.stop()
            if self.reader.fd is None and not self.background:self.state(False)
            self.msg('Keypad 已斷線')
        self.device.set_text('Keypad 離線')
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
                self.device.set_text('● Keypad')
                if self.running and not self.busy:self.sync()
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
        if self.background and self.running:
            self.set_visible(False)
            return True
        self.shutdown_devices()
        return False

    def shutdown_devices(self):
        self.closed=True
        self.cancel_status_timer()
        self.reader.close()
        self.desktop.close()
        self.stop()

def command_line(app, command):
    args=command.get_arguments()[1:]
    windows=app.get_windows()
    window=next((w for w in windows if isinstance(w,Editor)),None)
    if '--stop' in args:
        if window and window.background:
            window.background=False
            window.state(False)
            if window.dirty:
                window.desktop.close()
                window.msg('擴充功能已停止，請儲存尚未完成的編輯')
            else:
                window.shutdown_devices()
                window.destroy()
                app.quit()
        return 0
    if window is None:
        window=Editor(app)
        window.desktop.start(restore_only='--authorize' not in args)
    if '--background' in args:
        window.background=True
        if window.dirty:
            window.msg('請先儲存編輯，再啟用配置')
            window.present()
        elif not window.running:
            window.toggle(auto=True)
            if not window.running:window.present()
        else:
            window.hint.set_text('執行中 · 關閉視窗後會在背景繼續執行')
    else:
        window.present()
    return 0


if __name__=='__main__':
    if sys.argv[1:]==['--version']:
        print(f'MX Creative Keypad & Dialpad v{VERSION} · {COPYRIGHT}\n{CREDIT}')
        raise SystemExit(0)
    app=Gtk.Application(application_id='io.local.MXKeypad',
                        flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.connect('command-line',command_line)
    raise SystemExit(app.run(sys.argv))
