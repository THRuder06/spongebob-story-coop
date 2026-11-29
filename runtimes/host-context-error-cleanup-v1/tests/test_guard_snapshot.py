"""Offline receipt controls; no real Steam/game writes or remote networking claims."""
import ast
from pathlib import Path
import sys
import unittest

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from guard_snapshot import first_trigger


class GuardSnapshot(unittest.TestCase):
    def test_first_metadata_trip_retained_without_rebase(self):
        before={'remotecache.vdf':{'size':330,'mtime_ns':10}}
        observed={'remotecache.vdf':{'size':330,'mtime_ns':20}}
        content={'remotecache.vdf':{**before['remotecache.vdf'],'sha256':'original'}}
        receipt=first_trigger(None,'ORIGINAL_PATH_CHANGED:steam_app_0','steam_app_0',
            {'steam_app_0':Path('userdata/account/969990')},{'steam_app_0':Path('userdata/account/969990')},
            before,observed,content,['remotecache.vdf'],100,2.5)
        observed['remotecache.vdf']['mtime_ns']=30
        later=first_trigger(receipt,'later',None,{}, {},None,None,None,[],100,4)
        self.assertIs(receipt,later)
        self.assertEqual(receipt['metadata_observed']['remotecache.vdf']['mtime_ns'],20)
        self.assertEqual(receipt['metadata_before']['remotecache.vdf']['mtime_ns'],10)
        self.assertEqual(before['remotecache.vdf']['mtime_ns'],10)
        self.assertEqual(receipt['changed_paths'],['remotecache.vdf'])
        self.assertNotIn('sha256',receipt['metadata_observed']['remotecache.vdf'])

    def test_directory_discovery_trip_retains_scope_mapping(self):
        receipt=first_trigger(None,'NEW_ORIGINAL_STEAM_APP_DIRECTORY',None,{},
            {'steam_app_0':Path('new/969990')},None,None,None,[],100,3)
        self.assertEqual(receipt['paths_before'],{})
        self.assertIn('steam_app_0',receipt['paths_observed'])
        self.assertIsNone(receipt['metadata_observed'])

    def test_runtime_closes_before_telemetry_and_blocks_release(self):
        # Guard against accidentally moving disk writes/hashes ahead of close.
        tree=ast.parse((BASE/'runtime.py').read_text(encoding='utf-8'))
        loop=next(n for n in ast.walk(tree) if isinstance(n,ast.While) and ast.unparse(n.test)=='process.poll() is None')
        trip=next(n for n in loop.body if isinstance(n,ast.If) and ast.unparse(n.test)=='guard_trigger is not None')
        calls=[ast.unparse(n.func) for n in ast.walk(trip) if isinstance(n,ast.Call)]
        self.assertIn('guard.windows',calls)
        self.assertNotIn('pkg.write',calls)
        self.assertNotIn('guard.inventory',calls)
        release=next(n for n in ast.walk(loop) if isinstance(n,ast.If) and 'ready and (not sent)' in ast.unparse(n.test))
        self.assertIn("result['error'] is None",ast.unparse(release.test))
        self.assertIn('guard_trigger is None',ast.unparse(release.test))
        self.assertLess(trip.lineno,release.lineno)
        writes=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func)=='pkg.write'
            and 'guard-first-trigger.private.json' in ast.unparse(n)]
        self.assertEqual(len(writes),1)
        self.assertGreater(writes[0].lineno,loop.end_lineno)


if __name__=='__main__': unittest.main()
