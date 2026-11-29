"""Issue a NEW bounded target from fresh same-host Steam evidence; no expiry editing."""
import math,time
from targeted_startup import parse_target

def issue(target,live,world,*,pid,now,remaining,floor_sequence):
    def need(ok,reason):
        if not ok:raise ValueError(reason)
    need(type(now) is int and type(remaining) in (int,float) and math.isfinite(remaining),'clock_invalid')
    need(remaining>=45,'host_budget_too_short')
    need(live.get('evidence')=='RUNTIME_STEAM_LIVE_HOST' and live.get('valid') is True and live.get('initial_callback_verified') is True,'unverified_live_host')
    need(live.get('pid')==pid and live.get('sequence',0)>floor_sequence,'stale_or_wrong_process')
    need(-999<=now*1000-live.get('utc_ms',0)<=3000,'stale_native_snapshot')
    need(live.get('named_sessions')==1 and live.get('lobby_id')==target['lobby_id'],'native_session_changed')
    need(live.get('owner_id')==live.get('local_user_id')==target['host_id'],'native_owner_changed')
    need(live.get('members')==1 and live.get('member_ids')==[target['host_id']],'remote_membership_not_removed')
    need(live.get('metadata_callback_registered') is False and live.get('metadata_callback_listening') is False,'metadata_callback_pending')
    need(world.get('native_read_error') is None and -999<=now*1000-world.get('utc_ms',0)<=3000,'stale_world')
    o=world.get('own',{})
    need(world.get('driver')=='SteamNetDriver' and world.get('local_players')==1 and world.get('client_connections')==0
         and world.get('authority_game_mode')=='BP_PINE_GameMode_C' and world.get('server_connection')=='0'
         and '/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P.' in world.get('world',''),'host_world_not_ready')
    need(o.get('steam_id')==target['host_id'] and o.get('controller')==o.get('pawn_controller')==o.get('camera_controller')
         and all(o.get(k) not in (None,'','0') for k in ('controller','pawn','camera','player_state','input')),'host_possession_invalid')
    new=dict(target,expires_at=now+min(300,int(remaining)-10))
    # request_id identifies the same HOST attempt. New issuance identity is separate.
    # Old target and native30s admission deadlines are never modified.
    import json
    parse_target(json.dumps(new),expected_host=target['host_id'],now=now)
    return new

def service(work,run,info,target,live,world,remaining):
    import json,re
    import package as pkg
    path=work/'ticket-request.json'
    if not path.exists():return
    if path.stat().st_size>2048:raise ValueError('oversized_ticket_request')
    request=pkg.read(path)
    keys={'schema','run','pid','nonce','floor_sequence','requested_utc_ms'}
    if set(request)!=keys or request['schema']!='live-host-ticket-request-v1' or request['run']!=str(run) or request['pid']!=info['pid'] or not re.fullmatch('[a-f0-9]{32}',request['nonce']) or type(request['floor_sequence']) is not int or type(request['requested_utc_ms']) is not int:raise ValueError('invalid_ticket_request')
    age=time.time_ns()//1000000-request['requested_utc_ms']
    if not 0<=age<=10000:raise ValueError('ticket_request_expired')
    if not live or live.get('sequence',0)<=request['floor_sequence']:return
    folder=run/'tickets'/request['nonce'];folder.mkdir(parents=True,exist_ok=False)
    pkg.write(folder/'request.private.json',request)
    try:
        ticket=issue(target,live,world,pid=info['pid'],now=int(time.time()),remaining=remaining,floor_sequence=request['floor_sequence'])
        pkg.write(folder/'verified-host-target.private.json',ticket)
        receipt={'status':'issued','evidence':'FRESH_NATIVE_HOST_AND_STEAM_OBSERVATION','ticket':str(folder/'verified-host-target.private.json'),'native':live,'world':world,'pid_identity':info['process_identity']}
    except ValueError as e:receipt={'status':'rejected','reason':str(e),'native':live,'world':world}
    pkg.write(folder/'receipt.private.json',receipt)
    if pkg.read(path)!=request:raise ValueError('ticket_request_changed')
    path.unlink()
