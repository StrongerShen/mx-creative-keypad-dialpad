import io, shlex, shutil, subprocess, json, os
from pathlib import Path
from urllib.parse import urlparse
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
BIN = ROOT/'.deps/build/tools'
if not (BIN/'keypad-monitor').is_file():
    BIN = ROOT.parent/'local/bin'
CONFIG = Path(os.getenv('XDG_CONFIG_HOME') or Path.home()/'.config')/'mx-keypad/settings.json'
COLORS = ['#175c56','#245286','#564395','#913967','#984629','#776022','#3c643b','#384253']
ICONS = ['純文字','終端機','資料夾','地球','文件','計算機','調整','音量減','靜音','音量加','圖片']
ACTIONS = ['無動作','開啟程式','開啟網站','執行指令','降低音量','靜音切換','提高音量','輸入按鍵文字']
def key(name='',icon=0,color=7,action=0,value='',image=''):
    return dict(name=name,icon=icon,color=color,action=action,value=value,image=image)

def defaults():
    apps = ['Ptyxis','Nautilus','','TextEditor','Calculator','Settings']
    keys = [key(name,i+1,color,1,'org.gnome.'+apps[i]+'.desktop') for i,(name,color) in enumerate(zip(
        ['終端機','檔案','網頁','文字編輯','計算機','設定'],[0,1,2,3,4,5]))]
    keys[2] = key('網頁',3,2,2,'https://www.google.com/')
    keys.extend(key(label,i+7,7,i+4) for i,label in enumerate(['音量減','靜音','音量加']))
    return [keys,[key(str(i+1),0,i%8) for i in range(9)]]

def save(pages):
    CONFIG.parent.mkdir(parents=True,exist_ok=True)
    tmp = CONFIG.with_suffix('.tmp')
    tmp.write_text(json.dumps(pages, ensure_ascii=False,indent=2))
    tmp.replace(CONFIG)

def validate(k):
    a,v=k['action'],k['value'].strip()
    if a==1 and not v: raise ValueError('請選擇程式')
    if a==2 and (urlparse(v).scheme not in ('http','https') or not urlparse(v).hostname):
        raise ValueError('請輸入完整的 http 或 https 網址')
    if a==3:
        args=shlex.split(v)
        if not args or not shutil.which(args[0]): raise ValueError('找不到執行檔，請確認指令或完整路徑')
    if a==7 and not k['name']: raise ValueError('請輸入按鍵文字')
    if a==7 and not shutil.which('wl-copy'): raise ValueError('請安裝 wl-clipboard')
    if 4<=a<=6 and not shutil.which('wpctl'): raise ValueError('未安裝 wpctl')
    if k['icon']==10 and not Path(k['image']).is_file(): raise ValueError('請選取圖片')

@lru_cache(maxsize=64)
def font(size):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc', size, index=3)

@lru_cache(maxsize=128)
def render(name,icon,color,image,action=0,enter=False,**unused):
    bg=COLORS[color]
    im=Image.new('RGB',(354,354),bg)
    d=ImageDraw.Draw(im)
    white='#ffffff'
    def line(*p): d.line(p,fill=white,width=10,joint='curve')
    def rect(*p): d.rounded_rectangle(p,13,outline=white,width=10)
    def oval(*p): d.ellipse(p,outline=white,width=9)
    if icon==1:
        rect(86,53,268,197);line(119,94,151,125,119,156);line(172,155,225,155)
    if icon==2:
        line(89,187,89,61,155,61,175,85,267,85,267,187,85,187);line(90,113,266,113)
    if icon==3:
        oval(102,48,252,198);oval(142,48,212,198);line(105,123,250,123)
    if icon==4:
        rect(115,43,239,203)
        for y in (88,122,156):line(141,y,209 if y!=156 else 187,y)
    if icon==5:
        rect(116,41,238,205);line(138,82,218,82)
        for x in (146,177,208):
            for y in (122,159):d.ellipse((x-8,y-8,x+8,y+8),fill=white)
    if icon==6:
        for x,y in [(145,72),(213,124),(160,176)]:
            line(93,y,x-16,y);line(x+16,y,261,y);oval(x-19,y-19,x+19,y+19)
    if 7<=icon<=9:
        line(85,101,120,101,170,61,170,188,120,148,85,148,85,97)
        if icon==8:
            line(204,99,256,151);line(204,151,256,99)
        else:
            line(199,125,261,125)
            if icon==9:line(230,94,230,156)
    if icon==10:
        with Image.open(image) as src:
            side=180 if name else 354
            pic=ImageOps.contain(ImageOps.exif_transpose(src).convert('RGBA'),(side,side))
            im.paste(pic,((354-pic.width)//2,(236 if name else 354)//2-pic.height//2),pic)
    if name:
        for size in range(146 if not icon else 62,15,-2):
            b=d.textbbox((0,0),name,font=font(size))
            if b[2]-b[0]<324: break
        d.text(((354-b[0]-b[2])/2,(548 if icon else 354)/2-(b[1]+b[3])/2),name,font=font(size),fill=white)
    if action==7 and enter is True:
        if icon:
            art=im.resize((282,282),Image.Resampling.LANCZOS)
            im.paste(bg,(0,0,354,354))
            im.paste(art,(36,0))
        else:
            im.paste(im.crop((0,36,354,354)),(0,0))
            im.paste(bg,(0,318,354,354))
        d.rounded_rectangle((94,274,260,337),radius=19,fill=white)
        d.text((177,303),'Enter',anchor='mm',font=font(46),fill=bg)
    out=io.BytesIO()
    im.resize((118,118),Image.Resampling.LANCZOS).save(out,'JPEG',quality=92)
    return out.getvalue()

def upload(keys):
    for i,k in enumerate(keys):
        r=subprocess.run([BIN/'keypad-set-image',str(i),'-'],input=render(**k),capture_output=True,timeout=4)
        if r.returncode: raise RuntimeError(f'第 {i+1} 格寫入失敗，請檢查連線並重新套用')
