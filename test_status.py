"""GTK status regression tests using no physical devices or personal settings."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

@unittest.skipUnless(os.getenv('WAYLAND_DISPLAY') or os.getenv('DISPLAY'), 'GTK desktop required')
class StatusTests(unittest.TestCase):
    def setUp(self):
        import main
        self.main = main
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app = main.Gtk.Application(application_id='io.local.MXStatusTest.'+self._testMethodName,
                                   flags=main.Gio.ApplicationFlags.NON_UNIQUE)
        app.register()
        with patch.object(main, 'CONFIG', Path(tmp.name)/'settings.json'), \
             patch.object(main.Editor, 'check', return_value=False):
            self.w = main.Editor(app)
        self.addCleanup(self.w.destroy)
        self.addCleanup(self.w.shutdown_devices)
        self.w.state(True)
        self.launch = Mock()
        self.w.apps[self.w.pages[0][1]['value']] = self.launch
        self.w.press(1)
        self.launch.launch.assert_called_once()
        self.assertIn('檔案', self.w.status.get_text())

    def test_preview_selection(self):
        self.w.buttons[3].emit('clicked')
        self.assertEqual(self.w.index, 3)
        self.assertIn('文字編輯', self.w.status.get_text())
        self.launch.launch.assert_called_once()

    def test_feedback_expires(self):
        loop = self.main.GLib.MainLoop()
        self.main.GLib.timeout_add(3300, loop.quit)
        loop.run()
        self.assertNotIn('檔案', self.w.status.get_text())

    def test_page_change(self):
        self.w.state(False)
        self.w.turn(1)
        self.assertNotIn('檔案', self.w.status.get_text())

    def test_enter_option(self):
        w=self.w
        w.state(False)
        w.select(2)
        self.assertFalse(w.enter.get_visible())
        w.action.set_selected(7)
        w.name.set_text('按照建議')
        self.assertTrue(w.enter.get_visible())
        self.assertFalse(w.enter.get_active())
        before=self.main.render(**w.current)
        w.enter.set_active(True)
        self.assertNotEqual(before,self.main.render(**w.current))
        self.assertIn('Enter',w.buttons[2].get_tooltip_text())
        w.select(3)
        self.assertFalse(w.enter.get_active())
        w.select(2)
        self.assertTrue(w.enter.get_active())
        with patch.object(w.desktop,'type_text') as send:
            w.state(True)
            w.press(2)
            send.assert_called_once_with('按照建議',enter=True)
        w.state(False)
        w.action.set_selected(0)
        w.action.set_selected(7)
        self.assertFalse(w.enter.get_active())

    def test_credit_link(self):
        credit=self.w.status.get_next_sibling().get_last_child()
        self.assertEqual(credit.get_text(), self.main.CREDIT)
        self.assertTrue(credit.get_use_markup())
        self.assertIn('href="https://mit.com.tw"', credit.get_label())
        self.assertIn('MIT</b></a> - Made In Taiwan', credit.get_label())
