"""Linux evdev input for the Bluetooth MX Dialpad."""
import fcntl
import os
import struct
import subprocess
import time
from pathlib import Path
from gi.repository import GLib, GLibUnix

BUTTONS = ['左上', '右上', '左下', '右下']
TAPS = {'none':'無動作', 'mute':'靜音切換', 'down':'音量減', 'up':'音量加',
        'previous':'上一頁', 'next':'下一頁', 'switch':'切換應用程式',
        'back':'瀏覽器後退', 'forward':'瀏覽器前進'}
TURNS = {'none':'無動作', 'volume':'調整音量', 'scroll':'垂直捲動',
         'horizontal':'水平捲動', 'apps':'切換應用程式', 'pages':'Keypad 翻頁'}
DEFAULT = {'tap':['mute','switch','previous','next'],
           'dial':['volume','scroll','apps','pages','horizontal'],
           'wheel':['scroll','volume','horizontal','apps','pages']}
EVENT = struct.Struct('@llHHi')
GRAB = 0x40044590


class Gestures:
    def __init__(self):
        self.held = {}

    def feed(self, kind, code, value):
        if kind == 0 and code == 3:  # SYN_DROPPED
            self.held.clear()
        if kind == 1 and 275 <= code <= 278:
            i = code - 275
            if value == 1:
                self.held[i] = False
            elif value == 0 and self.held.pop(i, True) is False:
                return 'tap', i, 1
        # This device emits both coarse and high-resolution reports per step.
        if kind == 2 and value and code in (6, 8):
            modifier = next(reversed(self.held), -1)
            for k in self.held:
                self.held[k] = True
            return ('dial' if code == 6 else 'wheel'), modifier + 1, value


class Reader:
    def __init__(self, event, disconnected):
        self.event, self.disconnected = event, disconnected
        self.fd = self.watch = None
        self.grabbed = False

    def connect(self):
        if self.fd is not None:
            return True
        for node in Path('/sys/class/input').glob('event*'):
            if '0005:046D:BC00.' not in str(node.resolve()):
                continue
            fd = os.open('/dev/input/' + node.name, os.O_RDONLY | os.O_NONBLOCK)
            try:
                ids = struct.unpack('HHHH', fcntl.ioctl(fd, 0x80084502, bytes(8)))
                if ids[:3] != (5, 0x46d, 0xbc00):
                    os.close(fd)
                    continue
                self.watch = GLibUnix.fd_add_full(GLib.PRIORITY_DEFAULT, fd,
                    GLib.IO_IN | GLib.IO_ERR | GLib.IO_HUP, self.read)
            except Exception:
                os.close(fd)
                raise
            self.fd = fd
            self.keys = Gestures()
            return True
        return False

    def grab(self, active):
        if self.fd is not None and active != self.grabbed:
            fcntl.ioctl(self.fd, GRAB, int(active))
            self.grabbed = active
            self.keys = Gestures()

    def close(self):
        if self.watch:
            GLib.source_remove(self.watch)
        if self.fd is not None:
            os.close(self.fd)
        self.fd = self.watch = None
        self.grabbed = False

    def read(self, fd, condition, *_):
        try:
            data = os.read(fd, EVENT.size * 64)
        except BlockingIOError:
            return True
        except OSError:
            data = b''
        if not data:
            self.watch = None
            self.close()
            self.disconnected()
            return False
        for _, _, kind, code, value in EVENT.iter_unpack(data):
            gesture = self.keys.feed(kind, code, value)
            if gesture:
                self.event(*gesture)
        return True


class Actions:
    def __init__(self, portal, page):
        self.portal, self.page = portal, page
        self.last = {}

    def run(self, action, delta):
        sign = 1 if delta > 0 else -1
        interval = {'volume':.045, 'pages':.32, 'apps':.16}.get(action, 0)
        now = time.monotonic()
        if now - self.last.get((action, sign), 0) < interval:
            return
        self.last[action, sign] = now
        if action in ('volume', 'mute', 'down', 'up'):
            if action == 'mute':
                args = ['set-mute','@DEFAULT_AUDIO_SINK@','toggle']
            else:
                increase = action == 'up' or (action == 'volume' and sign > 0)
                args = ['set-volume','-l','1.0','@DEFAULT_AUDIO_SINK@','5%+' if increase else '5%-']
            subprocess.run(['wpctl', *args], check=True, timeout=2)
        elif action in ('previous', 'next', 'pages'):
            self.page({'previous':-1, 'next':1}.get(action, sign))
        elif action in ('scroll', 'horizontal'):
            self.portal.scroll(action == 'horizontal', max(-5, min(5, delta)))
        elif action in ('switch', 'apps', 'back', 'forward'):
            self.portal.shortcut(action, sign)
