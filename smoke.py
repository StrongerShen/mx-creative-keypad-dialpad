import tempfile,time
import model
from main import *
import main
temp=tempfile.TemporaryDirectory()
main.CONFIG=model.CONFIG=Path(temp.name)/"settings.json"
app=Gtk.Application(application_id='io.local.KeypadTest')
app.register()
w=Editor(app)
def wait():
    end=time.monotonic()+10
    while time.monotonic()<end:
        GLib.MainContext.default().iteration(False)
        time.sleep(.005)
        if not w.busy and w.get_width()>0:break
    print(w.get_width(),w.get_height(),w.device.get_text(),w.status.get_text(),flush=True)
    assert not w.busy
try:
    w.present()
    wait()
    assert w.path and w.monitor.poll() is None
    w.press(5)
    assert w.index==5
    w.press(162)
    assert w.page==1
    w.name.set_text('測試')
    w.color(1)
    assert w.current['name']=='測試' and w.current['color']==1
    w.press(161)
    assert w.page==0
    w.toggle()
    wait()
    assert w.running and json.loads(model.CONFIG.read_text())==w.pages
    w.turn(1)
    wait()
    assert w.running and w.page==1
    w.toggle()
finally:
    w.reader.close()
    w.stop()
    w.destroy()
