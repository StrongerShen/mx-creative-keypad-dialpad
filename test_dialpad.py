import unittest
from unittest.mock import Mock,patch
from dialpad import Gestures,Actions,DEFAULT
from desktop import Desktop

class TestDialpad(unittest.TestCase):
    def test_press_release(self):
        for i in range(4):
            g=Gestures()
            self.assertIsNone(g.feed(1,275+i,1))
            self.assertEqual(g.feed(1,275+i,0),('tap',i,1))
            self.assertIsNone(g.feed(1,275+i,0))

    def test_both_axes_and_modifiers(self):
        for axis,hi,group in [(6,12,'dial'),(8,11,'wheel')]:
            for delta in (-1,1):
                for index in range(5):
                    g=Gestures()
                    if index:g.feed(1,274+index,1)
                    self.assertIsNone(g.feed(2,hi,delta*120))
                    self.assertEqual(g.feed(2,axis,delta),(group,index,delta))
                    if index:self.assertIsNone(g.feed(1,274+index,0))

    def test_two_modifiers(self):
        g=Gestures()
        g.feed(1,275,1)
        g.feed(1,276,1)
        self.assertEqual(g.feed(2,6,1),('dial',2,1))
        self.assertIsNone(g.feed(1,276,0))
        self.assertEqual(g.feed(2,8,1),('wheel',1,1))
        self.assertIsNone(g.feed(1,275,0))

    @patch('dialpad.subprocess.run')
    def test_routing(self,run):
        portal,page=Mock(),Mock()
        a=Actions(portal,page)
        a.run('volume',1)
        self.assertEqual(run.call_args.args[0][-1],'5%+')
        a.run('scroll',-1)
        portal.scroll.assert_called_once_with(False,-1)
        a.run('apps',1)
        portal.shortcut.assert_called_once_with('apps',1)
        a.run('pages',-1)
        page.assert_called_once_with(-1)

    def test_portal_permission(self):
        d=Desktop.__new__(Desktop)
        d.ready=False
        with self.assertRaises(RuntimeError):d.scroll(False,1)
        d.ready=True
        d.session='/session'
        d.call=Mock()
        d.scroll(False,1)
        self.assertEqual(d.call.call_args.args[1].unpack(),('/session',{},0,-1))

    @patch("desktop.subprocess.run")
    def test_label_paste(self,run):
        d=Desktop.__new__(Desktop)
        d.ready=True
        d.timer=None
        d.key=Mock()
        d.type_text("好")
        self.assertEqual(run.call_args.kwargs["input"],"好".encode())
        self.assertEqual([item.args for item in d.key.call_args_list],
                         [(29,True),(47,True),(47,False),(29,False)])

    @patch("desktop.subprocess.run")
    def test_optional_enter(self,run):
        d=Desktop.__new__(Desktop)
        d.ready=True
        d.timer=None
        d.key=Mock()
        d.type_text("測試",enter=True)
        self.assertEqual([item.args for item in d.key.call_args_list],
                         [(29,True),(47,True),(47,False),(29,False),(28,True),(28,False)])
        d.key.reset_mock()
        run.side_effect=OSError()
        with self.assertRaises(OSError):
            d.type_text("測試",enter=True)
        d.key.assert_not_called()

if __name__=='__main__':unittest.main()
