"""OFFLINE policy tests; no Steam/native result is created or submitted."""
import copy,json,unittest
from live_ticket import issue
from session_budget import run_seconds
from targeted_startup import parse_target

class Policy(unittest.TestCase):
    def setUp(self):
        self.t={'schema':'m2b-target-v1','app_id':'969990','build_id':'5916469','host_id':'123','lobby_id':'456','request_id':'host-example','expires_at':999}
        self.l={'evidence':'RUNTIME_STEAM_LIVE_HOST','valid':True,'initial_callback_verified':True,'pid':42,'sequence':9,'utc_ms':1000123,'named_sessions':1,'lobby_id':'456','owner_id':'123','local_user_id':'123','members':1,'member_ids':['123'],'metadata_callback_registered':False,'metadata_callback_listening':False}
        self.w={'native_read_error':None,'utc_ms':1000123,'driver':'SteamNetDriver','local_players':1,'client_connections':0,'authority_game_mode':'BP_PINE_GameMode_C','server_connection':'0','world':'World /Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P.SpongeBobHouse_P','own':{'steam_id':'123','controller':'a','pawn_controller':'a','camera_controller':'a','pawn':'b','camera':'c','player_state':'d','input':'e'}}
    def call(self,**kw):return issue(self.t,self.l,self.w,**dict(pid=42,now=1000,remaining=600,floor_sequence=8,**kw))
    def test_new_issuance_no_old_mutation(self):
        old=copy.deepcopy(self.t);t=self.call();self.assertEqual(self.t,old);self.assertEqual(t['expires_at'],1300);self.assertEqual(t['request_id'],old['request_id'])
        with self.assertRaises(ValueError):parse_target(json.dumps(old),expected_host='123',now=1000)
        parse_target(json.dumps(t),expected_host='123',now=1000)
    def test_native_rejections(self):
        for key,v in [('valid',False),('initial_callback_verified',False),('pid',99),('sequence',8),('utc_ms',995000),('named_sessions',0),('lobby_id','777'),('owner_id','999'),('local_user_id','999'),('members',2),('member_ids',['123','888']),('metadata_callback_registered',True),('metadata_callback_listening',True)]:
            with self.subTest(key=key):
                old=self.l[key];self.l[key]=v
                with self.assertRaises(ValueError):self.call()
                self.l[key]=old
    def test_world_rejections(self):
        for k,v in [('client_connections',1),('local_players',2),('driver',''),('world','MainMenu'),('utc_ms',995000),('native_read_error','bad')]:
            with self.subTest(key=k):
                old=self.w[k];self.w[k]=v
                with self.assertRaises(ValueError):self.call()
                self.w[k]=old
        self.w['own']['pawn_controller']='wrong'
        with self.assertRaises(ValueError):self.call()
    def test_budget_and_no_deadline_extension(self):
        self.assertEqual(run_seconds('host','remote',False,900),900)
        self.assertEqual(run_seconds('client','remote',False,300),300)
        for role,seconds in [('host',901),('client',301),('host',19)]:
            with self.assertRaises(ValueError):run_seconds(role,'remote',False,seconds)
        with self.assertRaises(ValueError):run_seconds('host','remote',True,240)
        t=issue(self.t,self.l,self.w,pid=42,now=1000,remaining=60,floor_sequence=8);self.assertEqual(t['expires_at'],1050)
        with self.assertRaises(ValueError):issue(self.t,self.l,self.w,pid=42,now=1000,remaining=44,floor_sequence=8)

if __name__=='__main__':unittest.main()
