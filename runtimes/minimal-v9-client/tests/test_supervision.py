"""Offline supervisor boundary checks; never represent native Steam callbacks."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime import close_ready,require_ticket_budget,game_user_ready
from endpoints import connection_gate
class Supervision(unittest.TestCase):
    def test_game_user_readiness_uses_latest_complete_state(self):
        prefix='[JoinStoryClient] USER_STATE '
        ready=prefix+'has_user=true can_play_online=true\n'
        denied=prefix+'has_user=false can_play_online=true\n'
        self.assertFalse(game_user_ready(''))
        self.assertFalse(game_user_ready(denied))
        self.assertFalse(game_user_ready(prefix+'has_user=true can_play_online=false\n'))
        self.assertTrue(game_user_ready(denied+ready))
        self.assertFalse(game_user_ready(ready+denied))
    def test_fresh_ticket_budget(self):
        require_ticket_budget({'expires_at':1075},1000,75)
        with self.assertRaises(ValueError):require_ticket_budget({'expires_at':1074},1000,75)
        with self.assertRaises(ValueError):require_ticket_budget({'expires_at':1024},1000,60)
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
