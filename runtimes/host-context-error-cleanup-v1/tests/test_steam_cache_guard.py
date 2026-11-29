"""Filesystem policy tests only; never operate on Steam or real saves."""
import copy,hashlib,os,sys,unittest,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from steam_cache_guard import evaluate,verify_cache

class CachePolicy(unittest.TestCase):
    def setUp(self):
        self.root=Path(__file__).resolve().parents[2]/'analysis/steam-guard-context/fixtures'/uuid.uuid4().hex/'969990'
        self.root.mkdir(parents=True);self.path=self.root/'remotecache.vdf'
        self.path.write_bytes(b'original-cache')
        self.baseline={**self.meta(),'sha256':hashlib.sha256(self.path.read_bytes()).hexdigest()}
    def meta(self):
        s=self.path.stat();return {'size':s.st_size,'mtime_ns':s.st_mtime_ns}
    def check(self,scope='steam_app_0',changed=None):
        return evaluate(scope,self.root,{'remotecache.vdf':self.baseline},
                        {'remotecache.vdf':self.meta()},changed or [])
    def test_timestamp_only_accepts_without_rebase(self):
        saved=copy.deepcopy(self.baseline)
        os.utime(self.path,ns=(self.path.stat().st_atime_ns,self.baseline['mtime_ns']+1000000000))
        changes,r=self.check(changed=['remotecache.vdf'])
        self.assertEqual(changes,[]);self.assertTrue(r['metadata_changed'])
        self.assertEqual(self.baseline,saved)
    def test_unchanged_file_verified(self):
        changes,r=self.check();self.assertEqual(changes,[]);self.assertTrue(r['accepted'])
    def test_same_size_preserved_mtime_content_change_stops(self):
        self.path.write_bytes(b'altered--cache')
        os.utime(self.path,ns=(self.path.stat().st_atime_ns,self.baseline['mtime_ns']))
        changes,r=self.check();self.assertEqual(changes,['remotecache.vdf']);self.assertEqual(r['reason'],'cache_content_changed')
    def test_size_change_stops(self):
        self.path.write_bytes(b'x');self.assertEqual(self.check()[0],['remotecache.vdf'])
    def test_deletion_stops(self):
        self.path.unlink()
        changes,r=evaluate('steam_app_0',self.root,{'remotecache.vdf':self.baseline},{},['remotecache.vdf'])
        self.assertEqual(changes,['remotecache.vdf']);self.assertFalse(r['accepted'])
    def test_new_cache_stops(self):
        self.assertEqual(evaluate('steam_app_0',self.root,{}, {'remotecache.vdf':self.meta()},['remotecache.vdf'])[0],['remotecache.vdf'])
    def test_save_and_other_paths_remain_strict(self):
        for scope,changed in [('original_saved',['remotecache.vdf']),('steam_app_0',['remote/Slot1.sav']),('steam_app_0',['remotecache.vdf','temp.vdf'])]:
            changes,r=self.check(scope,changed);self.assertEqual(changes,changed);self.assertIsNone(r)
    def test_read_error_stops(self):
        def fail(*args):raise PermissionError('fixture sharing violation')
        self.assertFalse(verify_cache('steam_app_0',self.root,self.baseline,self.meta(),fail)['accepted'])
    def test_unstable_read_stops(self):
        def changed(handle,size):
            data=handle.read(size)
            os.utime(self.path,ns=(self.path.stat().st_atime_ns,self.baseline['mtime_ns']+1000000000))
            return data
        self.assertEqual(verify_cache('steam_app_0',self.root,self.baseline,self.meta(),changed)['reason'],'unstable_read')
    def test_hardlink_stops(self):
        os.link(self.path,self.root/'alias');self.assertFalse(self.check()[1]['accepted'])
    def test_wrong_app_scope_stops(self):
        self.assertFalse(verify_cache('steam_app_0',self.root.parent,self.baseline,self.meta())['accepted'])
    def test_poll_race_stops(self):
        observed=self.meta();os.utime(self.path,ns=(self.path.stat().st_atime_ns,self.baseline['mtime_ns']+1000000000))
        self.assertEqual(verify_cache('steam_app_0',self.root,self.baseline,observed)['reason'],'changed_since_metadata_poll')

if __name__=='__main__':unittest.main()
