"""Explicit future-sample capture; no inference from historical continuous logs.
Run from the matching frozen package. Unknown teardown fields remain unknown.
"""
import argparse,json,math,time
from pathlib import Path
import package as pkg
from acceptance import MAP,PHASES

def convert(s,role,target,cid):
    def need(v,msg):
        if not v:raise ValueError(msg)
    def vec(v):
        a=[v[k] for k in ('x','y','z')]
        need(all(type(x) in (int,float) and math.isfinite(x) for x in a),'invalid vector')
        return a
    hid=target['host_id'];ownid=hid if role=='host' else cid;other=cid if role=='host' else hid
    o=s['own'];m=s['measurement']
    need(s.get('evidence')=='RUNTIME' and not s.get('native_read_error') and not s.get('measurement_error'),'missing runtime measurement')
    need(MAP+'.' in s['world'] and s['local_players']==1 and s['driver']=='SteamNetDriver','wrong world')
    need(s['authority_game_mode']==('BP_PINE_GameMode_C' if role=='host' else '') and (s['server_connection']!='0')==(role=='client'),'wrong role')
    need(s['client_connections']==(1 if role=='host' else 0),'wrong connection count')
    need(role=='host' or s['native_peer']==hid,'wrong remote peer')
    need(o['steam_id']==ownid and o['controller']==o['pawn_controller']==o['camera_controller']==m['input_outer']==m['input_component_owner'],'owner mismatch')
    need(o['player']==s['local_player'] and all(o[k] not in ('0','',None) for k in ('controller','pawn','camera','player_state','input')),'missing possession')
    need(m['move_ignored'] is False and m['look_ignored'] is False,'input ignored')
    others=[p for p in m['pawns'].values() if p.get('steam_id')==other]
    need(len(others)==1 and others[0]['pawn']!=o['pawn'],'remote pawn ambiguous/missing')
    yaw=m['camera_rotation']['yaw'];need(type(yaw) in (int,float) and math.isfinite(yaw),'camera yaw absent')
    return dict(map=MAP,session_id=target['lobby_id'],host_id=hid,local_id=ownid,local_players=1,
        driver=s['driver'],standalone=False,dedicated=False,is_server=role=='host',
        server_connection=role=='client',client_connections=s['client_connections'],
        controller_player_id=o['steam_id'],controller_id=o['controller'],pawn_id=o['pawn'],camera_id=o['camera'],
        pawn_controller_id=o['pawn_controller'],camera_controller_id=o['camera_controller'],
        input_controller_id=m['input_outer'],input_enabled=True,camera_yaw=yaw,
        position=vec(m['position']),remote_position=vec(others[0]['position']),
        pawn_rotation=m['rotation'],camera_rotation=m['camera_rotation'],
        players=[dict(id=p['steam_id'],controller_id=p['controller'],pawn_id=p['pawn'],
                     pawn_controller_id=p['pawn_controller'],controller_player_id=p['steam_id']) for p in s['players']])

def capture(a):
    c=pkg.load(a.workspace);pkg.validate(c);w=Path(c['work']);active=pkg.read(w/'active.json');run=pkg.plain(active['run'])
    if not run.is_relative_to(w/'runs') or (run/'result.private.json').exists():raise ValueError('No active run')
    if pkg.read(run/'tested-package/manifest.json')!=pkg.read(pkg.BASE/'manifest.json'):raise ValueError('Wrong package')
    role='host' if run.name.endswith('-portable-host') else 'client'
    log=run/'worlds.private.jsonl'
    # Locate the actual collector output from its fixed launcher path.
    if not log.exists():raise ValueError('Live endpoint stream not available')
    launch=pkg.read(run/'launch.private.json')
    if launch['pid']!=active['pid']:raise ValueError('PID mismatch')
    out=run/'acceptance-phases.private.jsonl'
    previous=[json.loads(x) for x in out.read_text(encoding='utf-8').splitlines()] if out.exists() else []
    if len(previous)>=5 or a.phase!=PHASES[len(previous)]:raise ValueError('Phases must be captured once in strict order')
    # Require a new complete line after this explicit request, never a nearest old sample.
    start=time.time_ns()//1000000;deadline=time.monotonic()+6
    with log.open('r',encoding='utf-8') as f:
        f.seek(0,2);pending=''
        while time.monotonic()<deadline:
            if (run/'result.private.json').exists():raise ValueError('Process finished before capture')
            pending+=f.read()
            if '\n' in pending:
                line=pending.split('\n',1)[0];s=json.loads(line)
                if not start<=s['utc_ms']<=time.time_ns()//1000000:raise ValueError('Sample predates request')
                target=pkg.read(run/'verified-host-target.private.json') if role=='host' else launch['target']
                cid=a.expected_client
                if role=='client':cid=s['own']['steam_id']
                measured=convert(s,role,target,cid);measured['phase']=a.phase
                row={'schema':'explicit-runtime-phase-v1','phase':a.phase,'requested_utc_ms':start,
                    'captured_utc_ms':s['utc_ms'],'pid':active['pid'],'source_sequence':s['sequence'],
                    'raw':s,'sample':measured,'source':'EXPLICIT_REQUEST_THEN_NEW_RUNTIME_SAMPLE',
                    'cross_pc_clocks_synchronized':False}
                with out.open('a',encoding='utf-8') as dest:dest.write(json.dumps(row)+'\n')
                print(json.dumps(row,indent=2));return
            time.sleep(.1)
    raise TimeoutError('No new complete runtime sample; no phase written')

def export(a):
    run=a.run.resolve();data=pkg.read(run/'endpoint.json')
    rows=[json.loads(x) for x in (run/'acceptance-phases.private.jsonl').read_text(encoding='utf-8').splitlines()]
    if tuple(r['phase'] for r in rows)!=PHASES:raise ValueError('Five actual phases required')
    data['endpoint']['samples']=[r['sample'] for r in rows]
    data['endpoint']['scope']='EXPLICIT_PHASES_CLEANUP_UNKNOWN_FIELDS_PRESERVED'
    for k in ('owned_delegates_remaining','owned_pending_results'):data['endpoint']['cleanup'].setdefault(k,None)
    path=run/'phase-endpoint.json'
    with path.open('x',encoding='utf-8') as f:json.dump(data,f,indent=2)
    print(path)

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
    s=sub.add_parser('capture');s.add_argument('--workspace',type=Path,required=True);s.add_argument('--phase',choices=PHASES,required=True);s.add_argument('--expected-client')
    s=sub.add_parser('export');s.add_argument('--run',type=Path,required=True)
    a=p.parse_args();capture(a) if a.action=='capture' else export(a)
if __name__=='__main__':main()
