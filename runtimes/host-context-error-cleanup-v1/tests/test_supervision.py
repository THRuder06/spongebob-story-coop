"""Offline supervisor boundary checks; never represent native Steam callbacks."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime import close_ready
from endpoints import connection_gate
class Supervision(unittest.TestCase):
    def rows(self,*names):return [{'event':x}for x in names]
    def test_unreleased_restoration(self):
        self.assertTrue(close_ready(self.rows('startup_watch_restored','restored_both_slots')))
    def test_released_draining(self):
        self.assertTrue(close_ready(self.rows('startup_watch_restored','client_draining_until_exit')))
    def test_incomplete_teardown_denied(self):
        for names in [(),('startup_watch_restored',),('client_draining_until_exit',),('restored_both_slots',),('restore_failed','startup_watch_restored')]:
            self.assertFalse(close_ready(self.rows(*names)))
    def test_missing_connection_evidence_fails(self):
        result=connection_gate({'evidence':'RUNTIME','endpoints':{},'expected':{}})
        self.assertFalse(result['pass']);self.assertFalse(result['full_multiplayer_pass'])
if __name__=='__main__':unittest.main()
