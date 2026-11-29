"""Fail-closed active-player classification from ordered actual host observations.

Never edits game objects or raw samples. Retirement is earned by a previously
authenticated exact controller, adjacent observed connection removal and full
loss of its ownership/state. Unknown null objects are not retired by default.
"""
import re

MAP='/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P.'
POINTERS=('pawn','player_state','camera','player','input','pawn_controller','camera_controller')
FIELDS=('controller','steam_id','controller_role',*POINTERS)

def nonzero(value):
    return isinstance(value,str) and re.fullmatch('[0-9A-F]+',value) is not None and int(value,16)>0

class PlayerGuard:
    def __init__(self,host_id,client_id):
        if not host_id or not client_id or host_id==client_id:raise ValueError('invalid_expected_identities')
        self.host_id=host_id;self.client_id=client_id
        self.sequence=None;self.world=None;self.connections=None
        self.last_remote=None;self.known={};self.retired={};self.failure=None

    def observe(self,s):
        if not isinstance(s,dict):
            self.failure='invalid_sample_type'
            return {'pass':False,'reason':self.failure}
        report={'schema':'host-player-classification-v1','evidence':'RUNTIME_DERIVED_CLASSIFICATION',
                'source_sequence':s.get('sequence'),'source_utc_ms':s.get('utc_ms'),'pass':False,
                'raw_controllers':[],
                'active_controllers':[],'retired_controllers':[]}
        def need(ok,reason):
            if not ok:raise ValueError(reason)
        try:
            need(self.failure is None,'latched_failure:'+str(self.failure))
            need(s.get('evidence')=='RUNTIME' and 'native_read_error' in s and s['native_read_error'] is None,'missing_or_failed_native_evidence')
            n=s['sequence'];need(type(n) is int and (self.sequence is None or n==self.sequence+1),'missing_or_reordered_samples')
            need(s['local_players']==1 and type(s['local_players']) is int,'extra_or_invalid_local_players')
            need(s['driver']=='SteamNetDriver' and s['authority_game_mode']=='BP_PINE_GameMode_C' and s['server_connection']=='0','invalid_listen_world')
            need(MAP in s['world'] and nonzero(s['world_pointer']),'invalid_campaign_world')
            need(self.world is None or s['world_pointer']==self.world,'world_changed')
            connections=s['client_connections'];need(type(connections) is int and connections in (0,1),'extra_or_invalid_connections')
            players=s['players'];need(isinstance(players,list) and bool(players),'missing_controller_inventory')
            need(all(isinstance(p,dict) for p in players),'invalid_controller_record')
            ids=[p['controller'] for p in players]
            report['raw_controllers']=list(ids)
            need(all(nonzero(x) for x in ids) and len(ids)==len(set(ids)),'duplicate_or_invalid_controllers')
            own=s['own'];need(all(k in own for k in FIELDS),'missing_own_evidence')
            local=[p for p in players if p['controller']==own['controller']]
            need(len(local)==1 and all(local[0].get(k)==own[k] for k in FIELDS),'inconsistent_local_inventory')
            need(own['steam_id']==self.host_id and own['player']==s['local_player'] and nonzero(own['input']),'invalid_host_identity_or_input')
            known=dict(self.known);retired=dict(self.retired);active=[];remote=None
            for p in players:
                need(all(k in p for k in FIELDS),'missing_controller_fields')
                pc=p['controller'];uid=p['steam_id']
                need(uid in (None,self.host_id,self.client_id),'unexpected_steam_identity')
                need(p['controller_role']==3,'invalid_controller_role')
                empty=uid is None and all(p[k]=='0' for k in POINTERS) and p.get('pawn_role') is None
                if pc in retired:
                    need(empty,'retired_controller_reacquired_state')
                    report['retired_controllers'].append({'controller':pc,**retired[pc]});continue
                if empty:
                    need(pc in known and pc==self.last_remote and self.connections==1 and connections==0,'unknown_null_or_missing_retirement_lifecycle')
                    retired[pc]={'previous_steam_id':self.client_id,'authenticated_sequence':known[pc],
                                 'last_authenticated_sequence':self.sequence,'retired_sequence':n}
                    report['retired_controllers'].append({'controller':pc,**retired[pc]});continue
                need(uid is not None,'unidentified_controller')
                need(all(nonzero(p[k]) for k in ('pawn','player_state','camera','player')),'incomplete_active_possession')
                need(p['pawn_controller']==pc==p['camera_controller'] and p.get('pawn_role')==3,'inconsistent_active_ownership')
                if pc==own['controller']:
                    need(uid==self.host_id,'wrong_host_identity')
                else:
                    need(uid==self.client_id and connections==1,'unexpected_active_player_or_no_connection')
                    need(remote is None,'duplicate_active_remote_identity');remote=pc
                    known.setdefault(pc,n)
                active.append(p)
            need(len(active)<=2,'extra_active_players')
            for field in ('pawn','camera','player_state','player'):
                need(len({p[field] for p in active})==len(active),'shared_active_'+field)
            self.sequence=n;self.world=s['world_pointer'];self.connections=connections
            self.known=known;self.retired=retired;self.last_remote=remote
            report.update({'pass':True,'active_controllers':[p['controller'] for p in active],
                           'active_authenticated_players':len(active),'client_connections':connections,
                           'known_retirement_count':len(retired)})
        except (KeyError,TypeError,ValueError) as exc:
            self.failure=str(exc);report['reason']=self.failure
        return report
