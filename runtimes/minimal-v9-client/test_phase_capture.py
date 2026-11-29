"""OFFLINE schema tests only. Fixtures never go to a game or acceptance report."""
import copy,unittest
from phase_capture import convert,MAP

class CaptureContract(unittest.TestCase):
 def setUp(self):
  self.t={'host_id':'123','lobby_id':'456'}
  p={'steam_id':'123','controller':'a','pawn':'b','camera':'c','input':'d','player_state':'e','pawn_controller':'a','camera_controller':'a','player':'lp'}
  self.s={'evidence':'RUNTIME','world':MAP+'.House','local_players':1,'driver':'SteamNetDriver','authority_game_mode':'BP_PINE_GameMode_C','server_connection':'0','client_connections':1,'local_player':'lp','own':p,'players':[p],
   'measurement':{'input_outer':'a','input_component_owner':'a','move_ignored':False,'look_ignored':False,'position':dict(x=1,y=2,z=3),'rotation':dict(pitch=0,yaw=1,roll=0),'camera_rotation':dict(pitch=2,yaw=3,roll=4),'pawns':{'remote':dict(steam_id='789',pawn='remote',position=dict(x=7,y=8,z=9))}}}
 def test_preserves_measured_values(self):
  before=copy.deepcopy(self.s);r=convert(self.s,'host',self.t,'789')
  self.assertEqual(self.s,before);self.assertEqual(r['position'],[1,2,3]);self.assertEqual(r['remote_position'],[7,8,9]);self.assertEqual(r['camera_yaw'],3)
 def test_rejects_missing_remote_and_input(self):
  for change in ('remote','owner','ignored','yaw'):
   with self.subTest(change=change):
    old=copy.deepcopy(self.s)
    if change=='remote':self.s['measurement']['pawns']={}
    elif change=='owner':self.s['measurement']['input_outer']='foreign'
    elif change=='ignored':self.s['measurement']['move_ignored']=True
    else:self.s['measurement']['camera_rotation']['yaw']=float('nan')
    with self.assertRaises(ValueError):convert(self.s,'host',self.t,'789')
    self.s=old
 def test_rejects_measurement_error_and_wrong_role(self):
  self.s['measurement_error']='read failed'
  with self.assertRaises(ValueError):convert(self.s,'host',self.t,'789')
  del self.s['measurement_error']
  with self.assertRaises(ValueError):convert(self.s,'client',self.t,'789')
if __name__=='__main__':unittest.main()
