import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from desktop import Desktop, Gio

class PersistenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with patch.object(Gio,'bus_get_sync',return_value=Mock()):
            self.d=Desktop(Mock())
        self.d.token_path=Path(tmp.name)/'state'/'portal-token'
        self.d.request=Mock()

    def respond(self,method,values):
        params=Mock()
        params.unpack.return_value=(0,values)
        self.d.response(self.d.bus,None,None,None,None,params,method)

    def test_first_start_does_not_prompt(self):
        self.d.start(restore_only=True)
        self.d.request.assert_not_called()

    def test_restore_rotate_and_forget(self):
        d=self.d
        d.save_token('previous')
        d.start(restore_only=True)
        self.respond('CreateSession',{'session_handle':'/test'})
        opts=d.request.call_args.args[1]
        self.assertEqual(opts['persist_mode'].unpack(),2)
        self.assertEqual(opts['restore_token'].unpack(),'previous')
        self.respond('Start',{'devices':3,'restore_token':'next'})
        self.assertEqual(d.token_path.read_text(),'next')
        self.assertEqual(d.token_path.stat().st_mode & 0o777,0o600)
        d.start()
        self.assertFalse(d.token_path.exists())
        self.assertFalse(d.ready)

    def test_temporary_permission(self):
        self.d.save_token('old')
        self.respond('Start',{'devices':3})
        self.assertTrue(self.d.ready)
        self.assertFalse(self.d.persistent)
        self.assertFalse(self.d.token_path.exists())
