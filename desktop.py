"""User-approved XDG desktop portal session. Optional portal-managed persistence, no screen capture."""
from uuid import uuid4
import subprocess
from pathlib import Path
from tempfile import NamedTemporaryFile
from gi.repository import Gio, GLib

BUS = 'org.freedesktop.portal.Desktop'
PATH = '/org/freedesktop/portal/desktop'
REMOTE = 'org.freedesktop.portal.RemoteDesktop'
SESSION = 'org.freedesktop.portal.Session'
V = GLib.Variant


class Desktop:
    def __init__(self, status):
        self.status = status
        self.token_path = Path(GLib.get_user_state_dir())/'mx-keypad'/'portal-token'
        self.restore_token = None
        self.persistent = False
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.session = self.request_id = self.signal = self.timer = None
        self.ready = False

    def call(self, method, args):
        return self.bus.call_sync(BUS, PATH, REMOTE, method, args, None,
                                  Gio.DBusCallFlags.NONE, 3000, None).unpack()

    def save_token(self, token):
        path = self.token_path
        if not token:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, mode='w', delete=False) as f:
            f.write(token)
        Path(f.name).replace(path)

    def start(self, restore_only=False):
        if self.ready or self.request_id:
            if not restore_only:
                self.save_token(None)
                self.close('已結束桌面輸入並清除本機授權記錄')
            return
        try:
            self.restore_token = self.token_path.read_text().strip()
        except OSError:
            self.restore_token = None
        if restore_only and not self.restore_token:
            return
        self.status('正在恢復桌面輸入授權' if self.restore_token else '請在桌面確認輸入授權')
        self.request('CreateSession', {'session_handle_token':V('s','s'+uuid4().hex)})

    def request(self, method, opts):
        token = 'r'+uuid4().hex
        opts['handle_token'] = V('s', token)
        sender = self.bus.get_unique_name()[1:].replace('.', '_')
        path = f'{PATH}/request/{sender}/{token}'
        self.request_id = self.bus.signal_subscribe(BUS,'org.freedesktop.portal.Request',
            'Response',path,None,Gio.DBusSignalFlags.NONE,self.response,method)
        self.pending = path
        try:
            if method == 'CreateSession':
                args = V('(a{sv})',(opts,))
            elif method == 'SelectDevices':
                args = V('(oa{sv})',(self.session,opts))
            else:
                args = V('(osa{sv})',(self.session,'',opts))
            self.call(method,args)
        except GLib.Error as e:
            self.close(str(e))

    def response(self, bus, sender, path, iface, name, params, method):
        self.bus.signal_unsubscribe(self.request_id)
        self.request_id = None
        code, result = params.unpack()
        if code:
            if self.restore_token:self.save_token(None)
            self.close('未取得桌面輸入授權')
        elif method == 'CreateSession':
            self.session = result['session_handle']
            self.signal = bus.signal_subscribe(BUS,SESSION,'Closed',self.session,None,
                Gio.DBusSignalFlags.NONE,lambda *_:self.close('桌面輸入授權已結束'))
            options = {'types':V('u',3), 'persist_mode':V('u',2)}
            if self.restore_token:
                options['restore_token'] = V('s',self.restore_token)
            self.request('SelectDevices',options)
        elif method == 'SelectDevices':
            self.request('Start', {})
        elif result.get('devices',0) & 3 == 3:
            self.ready = True
            token = result.get('restore_token')
            self.restore_token = None
            try:
                self.save_token(token)
                self.persistent = bool(token)
            except OSError:
                self.persistent = False
            self.status('已記住桌面輸入授權' if self.persistent else '桌面輸入僅本次有效，未取得可保存的授權')
        else:
            self.close('需要鍵盤與指標兩項授權')

    def scroll(self, horizontal, steps):
        self.require()
        self.call('NotifyPointerAxisDiscrete',V('(oa{sv}ui)',
            (self.session,{},int(horizontal),steps if horizontal else -steps)))

    def require(self):
        if not self.ready:
            raise RuntimeError('請點選「授權桌面輸入」')

    def key(self, code, down):
        self.call('NotifyKeyboardKeycode', V('(oa{sv}iu)', (self.session,{},code,int(down))))

    def release(self):
        self.timer = None
        try:
            self.key(56,False)
        except GLib.Error as e:
            self.status(str(e))
        return False

    def shortcut(self, action, sign):
        self.require()
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        else:
            self.key(56,True)  # Left Alt
        reverse = action == 'apps' and sign < 0
        try:
            if reverse:
                self.key(42,True)
            code = {'back':105, 'forward':106}.get(action,15)
            self.key(code,True)
            self.key(code,False)
        finally:
            try:
                if reverse:
                    self.key(42,False)
            finally:
                self.timer = GLib.timeout_add(480 if action=='apps' else 90,self.release)

    def close(self, message='已結束桌面輸入授權'):
        if self.timer:
            GLib.source_remove(self.timer)
            self.release()
        if self.signal:
            self.bus.signal_unsubscribe(self.signal)
            self.signal = None
        if self.request_id:
            self.bus.signal_unsubscribe(self.request_id)
            self.request_id = None
            self.bus.call(BUS,self.pending,'org.freedesktop.portal.Request','Close',
                          None,None,Gio.DBusCallFlags.NONE,1500,None,None)
        if self.session:
            self.bus.call(BUS,self.session,SESSION,'Close',None,None,Gio.DBusCallFlags.NONE,1500,None,None)
        self.session = None
        self.ready = False
        self.status(message)

    def type_text(self, text, *, enter=False):
        self.require()
        if self.timer:
            GLib.source_remove(self.timer)
            self.release()
        if not text or any(ord(c)<32 or ord(c)==127 for c in text):
            raise ValueError('請使用可顯示的按鍵文字')
        subprocess.run(['wl-copy','--type','text/plain;charset=utf-8'],
                       input=text.encode(),check=True,timeout=2)
        self.key(29,True)
        try:
            self.key(47,True)
            self.key(47,False)
        finally:
            self.key(29,False)
        if enter:
            # Give the target time to read the Wayland clipboard before Return.
            import time
            time.sleep(0.10)
            self.key(28,True)
            self.key(28,False)
