"""Filesystem fixtures only; no game, saves, Steam or process launch."""
import sys,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import package as pkg
from recovery_checks import already_restored
from runtime import Deployment

class RecoveryState(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).resolve().parents[2]/'analysis/recovery-194033Z/fixtures'/uuid.uuid4().hex
        self.win=self.root/'copy';self.run=self.root/'run'
        self.win.mkdir(parents=True);self.run.mkdir()
        (self.win/'config.ini').write_bytes(b'original-config')
        self.d=Deployment(self.win,self.run)
        self.d.put('config.ini',b'test-config');self.d.put('observer.dll',b'fixture-only')
    def test_installed_uses_existing_restore(self):
        self.assertFalse(already_restored(self.win,self.run,self.d.records))
        self.d.restore()
        self.assertTrue(already_restored(self.win,self.run,self.d.records))
    def test_restored_is_no_write(self):
        self.d.restore();p=self.win/'config.ini';old=p.stat().st_mtime_ns
        self.assertTrue(already_restored(self.win,self.run,self.d.records))
        self.assertEqual(p.stat().st_mtime_ns,old)
        self.assertFalse((self.win/'observer.dll').exists())
    def test_changed_file_still_refused(self):
        p=self.win/'config.ini';p.write_bytes(b'legitimate-new-config')
        self.assertFalse(already_restored(self.win,self.run,self.d.records))
        with self.assertRaises(ValueError):self.d.restore()
        self.assertEqual(p.read_bytes(),b'legitimate-new-config')
        self.assertTrue((self.win/'observer.dll').exists())
    def test_changed_backup_refused(self):
        self.d.restore();Path(self.d.records['config.ini']['before']).write_bytes(b'changed')
        with self.assertRaises(ValueError):already_restored(self.win,self.run,self.d.records)
    def test_path_escape_refused(self):
        with self.assertRaises(ValueError):already_restored(self.win,self.run,{'../outside':self.d.records['config.ini']})
    def test_empty_receipt_refused(self):
        with self.assertRaises(ValueError):already_restored(self.win,self.run,{})
    def test_partial_restore_preserved(self):
        (self.win/'config.ini').write_bytes(b'original-config')
        self.assertFalse(already_restored(self.win,self.run,self.d.records))
        with self.assertRaises(ValueError):self.d.restore()
        self.assertTrue((self.win/'observer.dll').exists())

if __name__=='__main__':unittest.main()
