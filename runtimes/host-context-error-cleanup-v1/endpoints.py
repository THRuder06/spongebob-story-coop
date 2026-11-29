"""Actual endpoint capture and a connection-only gate. Never awards gameplay QA."""
import hashlib,json,struct,time,winreg
from pathlib import Path
from process_reader import Reader
from admission_health import summarize as admission_health
MAP='/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P'
def machine_id():
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Microsoft\Cryptography',0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
        value=winreg.QueryValueEx(k,'MachineGuid')[0]
    return hashlib.sha256(('storycoop-machine:'+value).encode()).hexdigest()
class Collector:
    def __init__(self,info,out):
        self.reader=Reader(info);self.out=Path(out);self.samples=[];self.seen=0
    def uid(self,ps):
        if ps=='0':return None
        p=int(ps,16);a=self.reader.q(p+672)
        if not a or self.reader.q(a)!=self.reader.base+0x250a120:return None
        uid=self.reader.q(a+24)
        return str(uid) if uid and self.reader.q(p+672)==a else None
    def peer(self,p):
        p=int(p,16);r=self.reader
        if not p or r.q(p)!=r.base+0x250f978 or r.read(p+0x1a00,1)!=b'\0':return None
        address=r.q(p+0x110)
        if not address or r.q(address)!=r.base+0x250a2c0 or r.q(address+8)!=r.base+0x250a120:return None
        uid=r.q(address+0x20)
        return str(uid) if uid and r.q(p+0x110)==address else None
    def poll(self,log):
        # Only game-generated prefixed records, never user-supplied summaries.
        lines=[x.split('[StoryEndpoint] ',1)[1] for x in log.splitlines() if '[StoryEndpoint] {' in x]
        for line in lines[self.seen:]:
            self.seen+=1
            try:
                s=json.loads(line);s['utc_ms']=time.time_ns()//1000000;s['evidence']='RUNTIME'
                for p in [s['own'],*s['players']]:p['steam_id']=self.uid(p['player_state'])
                for p in s.get('measurement',{}).get('pawns',{}).values():p['steam_id']=self.uid(p['player_state'])
                s['native_peer']=self.peer(s['server_connection'])
                if s.get('inventory_scope')=='active_session_graph_v1':
                    for connection in s['graph_connections'].values():
                        connection['native_peer']=self.peer(connection['connection'])
                s['native_read_error']=None
            except (ValueError,AssertionError,OSError,KeyError) as exc:
                s={'evidence':'RUNTIME','native_read_error':str(exc),'utc_ms':time.time_ns()//1000000}
            self.samples.append(s)
            with self.out.open('a',encoding='utf-8') as f:f.write(json.dumps(s)+'\n')
    def close(self):self.reader.k.CloseHandle(self.reader.h)
def export(run,role,target,expected_client,result,samples,events,statuses):
    expected={'host_id':target.get('host_id'),'client_id':expected_client,'session_id':target.get('lobby_id')}
    attempt=target.get('request_id','identity-only')
    endpoint={'evidence':'RUNTIME','attempt':attempt,'machine_id':machine_id(),
        'exit_code':result.get('exit_code'),'forced_termination':result.get('forced_termination'),
        'protected_unchanged':not any(result.get('protected_changes',{'unknown':['missing']}).values()),
        'native_identity_verified':any(s.get('own',{}).get('steam_id') for s in samples),
        'samples':samples,'native_task_events':events,'admission_statuses':statuses,
        'cleanup':{'process_exited':result.get('exit_code') is not None,
                   'supervised_close':result.get('close_sent',False),
                   'connection_closed':None,'session_removed':None,'late_success_rejected':None},
        'scope':'ACTIVE_SESSION_GRAPH_V1_NOT_GLOBAL_DISCOVERY_OR_OLD_M2B_ACCEPTANCE'}
    data={'schema':'m2b-endpoint-v1','role':role,'evidence':'RUNTIME','attempt':attempt,'expected':expected,'endpoint':endpoint}
    (Path(run)/'endpoint.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    return data
def connection_gate(data):
    checks={};out={'gate':'M2B_REAL_TWO_PC_CONNECTION_ONLY','pass':False,'full_multiplayer_pass':False,'checks':checks}
    try:
        host,client=data['endpoints']['host'],data['endpoints']['client'];e=data['expected']
        hid,cid,lobby=e['host_id'],e['client_id'],e['session_id']
        checks['runtime_distinct_players']=data['evidence']=='RUNTIME' and bool(hid and cid and lobby and hid!=cid)
        checks['two_machines']=host['machine_id']!=client['machine_id']
        for role,ep,uid in [('host',host,hid),('client',client,cid)]:
            checks[role+'_clean']=ep['exit_code']==0 and ep['forced_termination'] is False and ep['protected_unchanged'] is True
            def good(s):
                if s.get('native_read_error') or s.get('local_players')!=1 or s.get('driver')!='SteamNetDriver' or MAP not in s.get('world',''):return False
                p=s['own']
                owned=p['steam_id']==uid and p['controller']!='0' and p['pawn']!='0' and p['camera']!='0' and p['input']!='0'
                owned=owned and p['pawn_controller']==p['controller']==p['camera_controller'] and p['player']==s['local_player']
                if role=='client':return owned and s['authority_game_mode']=='' and s['server_connection']!='0' and s['native_peer']==hid and p['controller_role']==2 and p['pawn_role']==2
                players=s['players']
                return owned and s['authority_game_mode']=='BP_PINE_GameMode_C' and s['server_connection']=='0' and s['client_connections']==1 and len(players)==2 and {x['steam_id']for x in players}=={hid,cid} and len({x['pawn']for x in players})==2 and all(x['pawn']!='0' and x['pawn_controller']==x['controller'] and x['controller_role']==3 and x['pawn_role']==3 for x in players)
            selected=[s for s in ep['samples'] if good(s)]
            checks[role+'_owned_network_world']=len(selected)>=3
            out[role+'_matching_samples']=len(selected)
        events=client['native_task_events']
        checks['actual_join_task']=any(x['event']=='join_finalize_before' and x['requested_lobby']==lobby and x['result_lobby']==lobby and x['done']==1 and x['success']==1 and x['response']==1 for x in events)
        checks['native_admission_connected']=any(s['phase']==3 and s['lobby_id']==lobby and s['observed_owner']==hid and s['local_user']==cid and s['local_member'] is True for s in client['admission_statuses'])
        out['admission_health']=admission_health(client['admission_statuses'],events)
        checks['native_admission_no_terminal_failure']=out['admission_health']['pass']
        checks['both_process_exits_observed']=host['cleanup']['process_exited'] is True and client['cleanup']['process_exited'] is True
    except (ValueError,TypeError,KeyError):checks['complete_evidence']=False
    out['pass']=bool(checks) and all(checks.values())
    out['not_tested']=['independent input/movement/camera motion','replicated gameplay','remote disappearance after disconnect','late completion after cancellation','campaign synchronization']
    return out
