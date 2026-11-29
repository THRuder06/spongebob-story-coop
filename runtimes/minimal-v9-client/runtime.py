"""Opt-in, one-process native Host/Join test supervisor. Windows, Python stdlib."""
import argparse,datetime,json,os,shutil,subprocess,sys,time,uuid
from pathlib import Path
import package as pkg
from session_budget import run_seconds,connected_limit
from guard_snapshot import first_trigger
from steam_cache_guard import evaluate as evaluate_cache
from targeted_startup import parse_target,decimal_id
from admission_health import summarize as admission_health

read_observations={}
def read_json(p):
    try:
        value=pkg.read(p);read_observations[str(p)]={'ok':True,'operation':'json_read'};return value
    except (OSError,ValueError) as e:
        read_observations[str(p)]={'ok':False,'operation':'json_read','type':type(e).__name__,'errno':getattr(e,'errno',None),'winerror':getattr(e,'winerror',None),'message':str(e)};return None
def text(p):
    try:
        value=Path(p).read_text(encoding='utf-8',errors='replace');read_observations[str(p)]={'ok':True,'operation':'text_read','length':len(value)};return value
    except OSError as e:
        read_observations[str(p)]={'ok':False,'operation':'text_read','type':type(e).__name__,'errno':e.errno,'winerror':getattr(e,'winerror',None),'message':str(e)};return ''
def json_events(p):
    rows=[]
    for line in text(p).splitlines():
        try:rows.append(json.loads(line))
        except ValueError:pass # Partial last write; next poll reads it again.
    return rows
def close_ready(events):
    names={e['event'] for e in events}
    return 'startup_watch_restored' in names and (
        'restored_both_slots' in names or 'client_draining_until_exit' in names)
def require_ticket_budget(target,now,minimum):
    if target['expires_at']-now<minimum:
        raise ValueError('Fresh host ticket required: insufficient admission/world time budget')
def game_user_ready(log):
    states=[line.split('[JoinStoryClient] USER_STATE ',1)[1].strip() for line in log.splitlines()
            if '[JoinStoryClient] USER_STATE ' in line]
    return bool(states and states[-1]=='has_user=true can_play_online=true')
class Deployment:
    def __init__(self,win,run):self.win=win;self.run=run;self.records={}
    def put(self,relative,data):
        dst=pkg.plain(self.win/relative)
        if not dst.is_relative_to(self.win):raise ValueError('Deployment escapes copy')
        if str(relative) in self.records:raise ValueError('Duplicate deployment')
        saved=self.run/'deployment-before'/relative
        if dst.exists():
            if dst.stat().st_nlink!=1:raise ValueError('Linked deployment destination')
            saved.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(dst,saved)
        dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(data)
        self.records[str(relative)]={'before':str(saved) if saved.exists() else None,
            'before_sha256':pkg.sha(saved) if saved.exists() else None,'installed_sha256':pkg.sha(dst)}
        pkg.write(self.run/'deployment.json',self.records)
    def restore(self):
        for rel,r in self.records.items():
            p=pkg.plain(self.win/rel)
            if not p.is_relative_to(self.win) or pkg.sha(p)!=r['installed_sha256']:raise ValueError('Deployed file changed; preserve: '+rel)
            if r['before'] and pkg.sha(r['before'])!=r['before_sha256']:raise ValueError('Deployment backup changed')
        for rel,r in reversed(list(self.records.items())):
            p=self.win/rel
            if r['before']:shutil.copy2(r['before'],p)
            else:p.unlink()
def watched(c,guard):
    paths={'original_saved':Path(c['original_saved']),'original_game':Path(c['original'])}
    # Watch every account's app directory, plus directory discovery each poll.
    for i,p in enumerate(sorted(Path(c['steam_userdata']).glob('*/969990'))):paths['steam_app_'+str(i)]=p
    return paths
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('role',choices=['client','host','baseline']);p.add_argument('--workspace',type=Path,required=True)
    p.add_argument('--identity-hold-seconds',type=int,default=0)
    p.add_argument('--seconds',type=int,default=240);p.add_argument('--cloud-disabled-confirmed',action='store_true')
    p.add_argument('--accept-shared-profile-risk',action='store_true')
    p.add_argument('--ticket',type=Path);p.add_argument('--expected-host');p.add_argument('--expected-client')
    p.add_argument('--allow-native-join',action='store_true');p.add_argument('--allow-native-host',action='store_true')
    p.add_argument('--case',choices=['remote','self-reject','malformed','missing','cancel','identity'],default='remote')
    p.add_argument('--interactive-30m',action='store_true')
    p.add_argument('--ui-regression',action='store_true')
    p.add_argument('--menu-route-regression',action='store_true')
    a=p.parse_args()
    if not a.cloud_disabled_confirmed or not a.accept_shared_profile_risk:p.error('Manual Cloud confirmation and shared-profile risk acceptance are required')
    if not 0<=a.identity_hold_seconds<=120:p.error('Identity hold must be0..120 seconds')
    try:a.seconds=run_seconds(a.role,a.case,a.interactive_30m,a.seconds)
    except ValueError as e:p.error(str(e))
    if a.menu_route_regression and (a.role!='client' or a.case!='identity' or a.interactive_30m):p.error('Menu route regression requires bounded client identity mode')
    if a.ui_regression and (a.role!='host' or a.interactive_30m):p.error('UI bot requires a bounded host diagnostic')
    if a.role=='host' and (not a.allow_native_host or not a.expected_client):p.error('Host opt-in and intended client Steam ID required')
    if a.expected_client:decimal_id(a.expected_client)
    target={}
    if a.role=='client' and a.case in ('remote','self-reject'):
        if not a.allow_native_join or not a.ticket or not a.expected_host:p.error('Exact ticket, expected host and native join opt-in required')
        if a.ticket.stat().st_size>2048:p.error('Oversized target file')
        target=parse_target(a.ticket.read_text(encoding='utf-8'),expected_host=a.expected_host,now=int(time.time()))
        if a.case=='remote':require_ticket_budget(target,int(time.time()),75)
    c=pkg.load(a.workspace);pkg.validate(c)
    work=Path(c['work']);win=Path(c['dev'])/pkg.REL.parent;exe=win/pkg.REL.name
    os.environ['GAMESLOT_DIR']=str(work/'portable-gameslot')
    import guard_support as guard
    from endpoints import Collector,export
    from process_watch import Watch
    if a.role!='baseline' and not guard.gameslot.pids_named('steam.exe'):raise RuntimeError('Steam is not running; sign in manually before this test')
    if guard.gameslot.pids_named(exe.name):raise RuntimeError('Game already running; no interference')
    if (work/'active.json').exists():raise RuntimeError('Unclean previous run; inspect/recover before launch')
    if (work/'cancel.txt').exists():raise RuntimeError('Stale cancellation marker; inspect/recover before launch')
    if a.role=='baseline' and any((win/n).exists() for n in pkg.LOADER):raise RuntimeError('Baseline requires copy without loader; never silently disable installed mods')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    run=work/'runs'/(stamp+'-portable-'+a.role);run.mkdir(parents=True)
    for name,h in pkg.verify_package()['files'].items():
        src=pkg.BASE/name;dst=run/'tested-package'/name
        if pkg.sha(src)!=h:raise RuntimeError('Package changed during freeze')
        dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
    shutil.copy2(pkg.BASE/'manifest.json',run/'tested-package/manifest.json')
    deployment=Deployment(win,run);mod=win/'Mods/JoinStoryClient';native=win/'Mods/M2bNativeBridge'
    runtime_names=['profile-detail.bin','profile-detail-io-error.txt','tick-gaps.jsonl','tick-gaps-io-error.txt','ui-first-failure.private.json','ui-first-failure-io-error.txt','teardown.jsonl','teardown-io-error.txt','result-observer.jsonl','client-request.txt','client-request.txt.tmp','client-status.json',
        'client-status.json.tmp','cancel.txt','world-sample.txt','ui-input-sample.txt']
    host_names=['request.txt','response.json','response.json.tmp','audit-ready.txt','audit-complete.txt','result-observer.jsonl']
    for folder,names in [(mod,runtime_names),(native,host_names if a.role=='host' else [])]:
        if any((folder/n).exists() for n in names):raise RuntimeError('Stale IPC; inspect instead of deleting')
    profile=Path(c['profile']);temp=work/'profile/Temp';temp.mkdir(parents=True,exist_ok=True)
    workspace_before={}
    for scope in ('SaveGames','Config/WindowsNoEditor'):
        folder=profile/'Saved'/scope
        for source in pkg.files(folder):
            rel=source.relative_to(profile/'Saved');dst=run/'workspace-saved-before'/rel
            dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dst)
            digest=pkg.sha(source)
            if pkg.sha(dst)!=digest:raise RuntimeError('Workspace save backup mismatch')
            workspace_before[str(rel)]={'sha256':digest,'size':source.stat().st_size}
    pkg.write(run/'workspace-saved-before.private.json',workspace_before)
    canary=profile/'Saved/SaveGames/M1aPathProbe_6c2a9d57.sav';canary_bytes=b'M1a read-only existence probe. Not a game save.\n'
    for folder in [canary.parent,Path(c['original_saved'])/'SaveGames']:
        for name in [canary.name,'M1aPathProbe_6c2a9d57_Missing.sav']:
            if (folder/name).exists():raise RuntimeError('Canary exists; preserve and inspect')
    paths=watched(c,guard);before={k:guard.inventory(v,k!='original_game') for k,v in paths.items()}
    meta={k:guard.inventory(v,False)for k,v in paths.items()}
    pkg.write(run/'before.private.json',{'paths':{k:str(v)for k,v in paths.items()},'protected':before})
    pkg.write(run/'guard-baseline.private.json',{'paths':{k:str(v)for k,v in paths.items()},'metadata':meta})
    info={'argv':[], 'pid':None,'cwd':str(win),'role':a.role,'target':target,'case':a.case,'interactive_30m':a.interactive_30m,'hard_cap_seconds':a.seconds,'ui_regression':a.ui_regression,'menu_route_regression':a.menu_route_regression}
    result={'exit_code':None,'forced_termination':False,'close_sent':False,'error':None}
    guard_trigger=None
    cache_observations={};cache_polls=0
    events=[];statuses=[];collector=None;process=None;capture=None;lease=False;canary_created=False
    owner='storycoop-'+stamp;cancel_at=None;armed=None;sent=False;capture_started=False;host_ready=False;saved_ok=False;watch=None;identity_ready_at=None;connected_at=None
    started=time.monotonic();last_log='';native_exit_observed=False;native_heartbeat=started;event_count=0;world_heartbeat=started
    pkg.write(work/'active.json',{'run':str(run),'pid':None,'owner':owner})
    try:
        if guard.gameslot.main(['acquire','--owner',owner,'--exclusive','--ttl',str(a.seconds+120),'--wait','0'])!=0:raise RuntimeError('Game slot busy')
        lease=True
        if a.role!='baseline':
            for name in pkg.LOADER:
                if pkg.sha(Path(c['loader'])/name)!=pkg.LOADER[name]:raise RuntimeError('Loader cache pin mismatch')
                deployment.put(name,(Path(c['loader'])/name).read_bytes())
            settings=(pkg.BASE/'payload/UE4SS-settings.ini').read_bytes()
            if a.role=='host':settings=settings.replace(b'HookProcessInternal = 0',b'HookProcessInternal = 1').replace(b'HookProcessLocalScriptFunction = 0',b'HookProcessLocalScriptFunction = 1')
            deployment.put('UE4SS-settings.ini',settings)
            mods=['JoinStoryClient','StoryEndpoint'] if a.role=='client' else ['M2aHost','M2bSessionAnchor','M2bNativeBridge','M2bSerialHost','JoinStory','StoryEndpoint']
            for name in mods:
                for src in (pkg.BASE/'payload'/name).rglob('*'):
                    if src.is_file():
                        rel=Path('Mods')/name/src.relative_to(pkg.BASE/'payload'/name)
                        if a.role=='client' and rel.name=='client.lua':rel=rel.with_name('main.lua')
                        deployment.put(rel,src.read_bytes())
            deployment.put('Mods/mods.txt',b'JoinStoryClient : 1\n' if a.role=='client' else b'M2bSerialHost : 1\n')
            if a.role=='client':
                if a.menu_route_regression:deployment.put('Mods/JoinStoryClient/menu-route-test.txt',b'NATIVE_REGISTRATION_ONLY\n')
                if a.case=='identity':deployment.put('Mods/JoinStoryClient/dispatch-test.txt',b'NEGATIVE_DISPATCH_ONLY\n')
                deployment.put('Mods/JoinStoryClient/budget-ticks.txt',str(a.seconds*4).encode())
                deployment.put('Mods/JoinStoryClient/expected-save-path.txt',str(profile/'Saved').encode('utf-8'))
            else:
                if a.ui_regression:deployment.put('Mods/M2bSerialHost/ui-regression.txt',b'BOUNDED_UI_BOT\n')
                deployment.put('Mods/M2aHost/enable-host-once.txt',b'PRIVATE_STORY_TEST\n')
                deployment.put('Mods/StoryEndpoint/expected-save-path.txt',str(profile/'Saved').encode('utf-8'))
            canary.parent.mkdir(parents=True,exist_ok=True);canary.write_bytes(canary_bytes);canary_created=True
            pkg.write(run/'canary.private.json',{'path':str(canary),'sha256':pkg.sha(canary),'removed':False})
        argv=[str(exe),'-UserDir='+str(profile),'-GameUserSettingsINI='+str(profile/'Saved/Config/WindowsNoEditor/GameUserSettings.ini'),
            '-windowed','-ResX=960','-ResY=540','-nosplash','-log','-abslog='+str(run/'game.log')]
        if a.role=='client':argv+=['+connect_lobby','0']
        env=os.environ.copy();env.update(TEMP=str(temp),TMP=str(temp),SteamAppId='969990',SteamGameId='969990')
        si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=7
        if (win/'UE4SS.log').exists():shutil.copy2(win/'UE4SS.log',run/'UE4SS.before.log')
        launch_wall=time.time();watch=Watch(run/'processes.private.jsonl',exe)
        with (run/'stdout.txt').open('wb') as out,(run/'stderr.txt').open('wb') as err:
            process=subprocess.Popen(argv,cwd=win,env=env,stdout=out,stderr=err,startupinfo=si,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        guard.gameslot.register_pid(owner,process.pid)
        info.update(argv=argv,pid=process.pid,process_identity=guard.gameslot.process_info(process.pid))
        pkg.write(run/'launch.private.json',info);pkg.write(work/'active.json',{'run':str(run),'pid':process.pid,'identity':info['process_identity'],'owner':owner})
        print(json.dumps({'started':process.pid,'run':str(run),'role':a.role}),flush=True)
        collector=Collector(info,run/'worlds.private.jsonl') if a.role!='baseline' else None
        while process.poll() is None:
            now=time.monotonic();elapsed=now-started
            current_paths=watched(c,guard)
            if paths!=current_paths:
                result['error']='NEW_ORIGINAL_STEAM_APP_DIRECTORY'
                guard_trigger=first_trigger(guard_trigger,result['error'],None,paths,current_paths,
                    None,None,None,[],process.pid,elapsed)
            for k,v in paths.items():
                if guard_trigger is not None:break
                observed_meta=guard.inventory(v,False)
                changed=guard.changes(meta[k],observed_meta)
                changed,cache_receipt=evaluate_cache(k,v,before[k],observed_meta,changed)
                if cache_receipt is not None:
                    cache_polls+=1
                    if cache_receipt.get('metadata_changed') or not cache_receipt['accepted']:
                        key=(k,repr(observed_meta.get('remotecache.vdf')),cache_receipt.get('reason'))
                        if key not in cache_observations:
                            if len(cache_observations)>=4096:
                                changed=['remotecache.vdf']
                                cache_receipt=dict(cache_receipt,accepted=False,reason='receipt_limit')
                            else:cache_observations[key]=dict(cache_receipt,utc_ns=time.time_ns())
                if changed:
                    result['error']='ORIGINAL_PATH_CHANGED:'+k
                    guard_trigger=first_trigger(guard_trigger,result['error'],k,paths,current_paths,
                        meta[k],observed_meta,before[k],changed,process.pid,elapsed)
                    if cache_receipt is not None:
                        guard_trigger['cache_verification']=cache_receipt
                        guard_trigger['limitations']='Polling snapshot; cache_verification describes the preceding bounded read, not writer attribution.'
                    break
            if guard_trigger is not None:
                # Close immediately, BEFORE telemetry I/O or any invitation release.
                if cancel_at is None:cancel_at=now
                guard.windows(process.pid,close=True);result['close_sent']=True
                if guard_trigger['close_requested_utc_ns'] is None:
                    guard_trigger['close_requested_utc_ns']=time.time_ns()
            other=[pid for pid in guard.gameslot.pids_named(exe.name) if pid!=process.pid]
            other=list(set(other)|(watch.games-{process.pid}))
            if other:result['error']='UNEXPECTED_GAME_PROCESS:'+str(other)
            if watch.error:result['error']='PROCESS_WATCH_FAILED:'+watch.error
            logpath=win/'UE4SS.log'
            log=text(logpath) if logpath.exists() and logpath.stat().st_mtime>=launch_wall else ''
            last_log=log
            if collector:
                old_samples=len(collector.samples);collector.poll(log)
                if len(collector.samples)>old_samples:world_heartbeat=now
                if a.role=='host' and host_ready:
                    for s in collector.samples[old_samples:]:
                        ids=[x.get('steam_id') for x in s.get('players',[])]
                        if len(ids)>2 or any(x and x not in (target['host_id'],a.expected_client) for x in ids):result['error']='UNEXPECTED_HOST_PLAYER_IDENTITY'
                    if now-world_heartbeat>15:result['error']='HOST_ENDPOINT_STALLED'
            if any(x in log for x in ['WORLD_ERROR','Error: serial','[M2aHost] ERROR','[M2bNative] ERROR','[M2aObserver] sample=0 scope=observer stop=FAIL']):result['error']='OBSERVER_ERROR'
            if '[M2aObserver]' in log and 'status=FAIL' in log:result['error']='HOST_OBSERVER_FAILED'
            saved_ok='[StoryCoop] SAVE_GUARD_OK' in log if a.role=='client' else 'SAVE_PATH_CANARY positive=true negative=false' in log
            if a.role=='client':
                events=json_events(mod/'result-observer.jsonl');names={e['event']for e in events}
                if len(events)>event_count:native_heartbeat=now;event_count=len(events)
                if armed is not None and cancel_at is None and now-native_heartbeat>10:result['error']='NATIVE_OBSERVER_STALLED'
                status=read_json(mod/'client-status.json')
                if status and (not statuses or status!=statuses[-1]):statuses.append(status)
                if status and status.get('phase')==3 and status.get('failure')==0 and connected_at is None:
                    connected_at=now;print('CONNECTED_SESSION_TIMER_STARTED',flush=True)
                if connected_limit(now,connected_at,a.interactive_30m) and cancel_at is None:
                    cancel_at=now;print('CONNECTED_30_MINUTE_LIMIT_REACHED',flush=True)
                if 'deferred_client_armed_no_invite' in names and armed is None:armed=now
                ready=armed is not None and saved_ok and any(e.get('dispatch_ready') for e in events)
                ready=ready and bool(status and status.get('local_user') not in (None,'0'))
                ready=ready and game_user_ready(log) and '[StoryCoop] SETTINGS_READY' in log
                if ready and not sent and result['error'] is None and guard_trigger is None:
                    if target:
                        if a.case=='self-reject' and status['local_user']!=target['host_id']:raise RuntimeError('Self test target is not local Steam identity')
                        if a.expected_client and status['local_user']!=a.expected_client:raise RuntimeError('Unexpected client Steam identity')
                        parse_target(json.dumps(target),expected_host=a.expected_host,now=int(time.time()))
                        if a.case=='remote':require_ticket_budget(target,int(time.time()),60)
                        message=f"{time.time_ns()//1000000} {process.pid} {target['expires_at']} {target['lobby_id']} {target['host_id']}\n"
                    elif a.case=='malformed':message=f'1 {process.pid} {int(time.time())+30} 9223372036854775808 1\n'
                    else:message=None
                    if message:
                        pkg.write(run/'request-binding.private.json',{'pid':process.pid,'process_identity':info['process_identity'],
                            'target':target,'generation':message.split()[0],'native_arguments':['+connect_lobby','0'],
                            'game_user_ready_at_request':game_user_ready(log)})
                        temp_request=mod/'client-request.txt.tmp';temp_request.write_text(message,encoding='ascii');temp_request.replace(mod/'client-request.txt')
                    sent=True
                    if status and status.get('local_user') not in (None,'0'):print('LOCAL_STEAM_ID '+status['local_user'],flush=True)
                if status and status.get('shutdown_required') and cancel_at is None:cancel_at=now
                if ready and a.case=='identity' and identity_ready_at is None:identity_ready_at=now
                if ready and a.case=='cancel' and cancel_at is None:cancel_at=now
                if identity_ready_at is not None and now-identity_ready_at>=a.identity_hold_seconds and cancel_at is None:cancel_at=now
                if a.case=='missing' and armed and now-armed>=10 and cancel_at is None:cancel_at=now
                if not ready and elapsed>=45 and result['error'] is None:
                    pkg.write(run/'readiness-first-failure.private.json',{'schema':'readiness-first-failure-v1','elapsed':elapsed,'armed':armed is not None,'saved_ok':saved_ok,'dispatch_ready_events':sum(bool(e.get('dispatch_ready')) for e in events),'status':status,'game_user_ready':game_user_ready(log),'settings_ready':'[StoryCoop] SETTINGS_READY' in log,'sent':sent,'identity_ready_elapsed':None if identity_ready_at is None else now-identity_ready_at,'reads':dict(read_observations),'policy':'existing immediate error unchanged'})
                    result['error']='GAME_USER_READY_TIMEOUT' if saved_ok and not game_user_ready(log) else 'STARTUP_OR_SAVE_GUARD_TIMEOUT'
                if a.case=='malformed' and armed and now-armed>15 and not (status and status.get('shutdown_required')):result['error']='MISSING_REJECTION'
            elif a.role=='host':
                if not capture_started and saved_ok and '[M2bAnchor] HOST ' in log and '[M2aHost] WORLD' in log:
                    with (run/'host-capture.stdout').open('wb') as out:
                        capture=subprocess.Popen([sys.executable,'-B',str(pkg.BASE/'host_capture.py'),'--workspace',str(work),str(run)],stdout=out,stderr=subprocess.STDOUT)
                    capture_started=True;capture_time=now
                if capture and capture.poll() is not None:
                    if capture.returncode:result['error']='HOST_CAPTURE_FAILED'
                    elif not host_ready:
                        target=read_json(run/'verified-host-target.private.json');host_ready=bool(target)
                        if host_ready:print(json.dumps({'HOST_READY':True,'host_id':target['host_id'],'ticket':str(run/'verified-host-target.private.json'),'expires_at':target['expires_at']}),flush=True)
                if capture and capture.poll() is None and now-capture_time>85:result['error']='HOST_CAPTURE_TIMEOUT'
                if not host_ready and elapsed>100:result['error']='HOST_READY_TIMEOUT'
            cancelled=(work/'cancel.txt').exists()
            if cancelled and text(work/'cancel.txt').strip()!=str(run):result['error']='STALE_OR_INVALID_CANCEL_MARKER'
            if cancelled or elapsed>=a.seconds or result['error']:
                if cancel_at is None:cancel_at=now
            if cancel_at is not None:
                if a.role=='client':
                    (mod/'cancel.txt').write_text('cancel\n')
                    # A released invite intentionally keeps result-denial hooks
                    # alive until exit. That draining receipt is safe to close.
                    can_close=close_ready(events)
                else:can_close=True
                # User initialization timeout is a controlled refusal: let Lua
                # restore passive hooks before WM_CLOSE. Other guard errors
                # retain immediate shutdown and the bounded fallback is intact.
                urgent_error=result['error'] and result['error']!='GAME_USER_READY_TIMEOUT'
                if can_close or urgent_error or now-cancel_at>5:
                    guard.windows(process.pid,close=True);result['close_sent']=True
                if now-cancel_at>18:
                    result['forced_termination']=True;process.terminate();process.wait(timeout=10);break
            time.sleep(.25)
        result['exit_code']=process.returncode;native_exit_observed=True
    except (Exception,KeyboardInterrupt) as exc:
        import traceback
        (run/'exception.private.txt').write_text(traceback.format_exc(),encoding='utf-8')
        result['error']=repr(exc)
    finally:
        if process and process.poll() is None:
            if a.role=='client':(mod/'cancel.txt').write_text('cancel\n')
            deadline=time.monotonic()+5
            while a.role=='client' and time.monotonic()<deadline and process.poll() is None:
                if close_ready(json_events(mod/'result-observer.jsonl')):break
                time.sleep(.1)
            guard.windows(process.pid,close=True);result['close_sent']=True
            try:process.wait(timeout=12)
            except subprocess.TimeoutExpired:result['forced_termination']=True;process.terminate();process.wait(timeout=10)
        if process:result['exit_code']=process.returncode
        if capture and capture.poll() is None:capture.terminate();capture.wait(timeout=10)
        if collector:collector.close()
        if watch:watch.close()
        if lease:guard.gameslot.release(owner)
        if a.role=='client':
            # Do not lose a terminal status written after the final polling cycle.
            final_status=read_json(mod/'client-status.json')
            if final_status and (not statuses or final_status!=statuses[-1]):statuses.append(final_status)
        for folder,names,prefix in [(mod,runtime_names,'client-'),(native,host_names if a.role=='host' else [],'host-')]:
            for name in names:
                path=folder/name
                if path.exists():shutil.copy2(path,run/(prefix+name));path.unlink()
        if canary_created:
            if canary.read_bytes()!=canary_bytes:result['error']='CANARY_CHANGED';raise RuntimeError('Canary changed; preserve deployment')
            canary.unlink()
            pkg.write(run/'canary.private.json',{'path':str(canary),'sha256':__import__('hashlib').sha256(canary_bytes).hexdigest(),'removed':True})
        if (win/'UE4SS.log').exists() and a.role!='baseline':shutil.copy2(win/'UE4SS.log',run/'UE4SS.log')
        if process is None or process.poll() is not None:deployment.restore()
        after={k:guard.inventory(v,k!='original_game')for k,v in paths.items()}
        # Process has exited and temporary deployment is restored. Never rebase.
        pkg.write(run/'guard-final.private.json',{'utc_ns':time.time_ns(),'protected':after})
        pkg.write(run/'steam-cache-guard.private.json',{'schema':'steam-cache-content-guard-v1',
            'verified_polls':cache_polls,'observations':list(cache_observations.values()),
            'baseline_rewritten':False,'policy':'Exact remotecache bytes verified each poll; other metadata changes fatal'})
        if guard_trigger is not None:pkg.write(run/'guard-first-trigger.private.json',guard_trigger)
        result.update(interactive_30m=a.interactive_30m,hard_cap_seconds=a.seconds,connected_seconds=round(time.monotonic()-connected_at,2) if connected_at is not None else None,protected_changes={k:guard.changes(before[k],after[k],k!='original_game')for k in paths},elapsed_seconds=round(time.monotonic()-started,2),saved_root_verified=saved_ok)
        pkg.write(run/'result.private.json',result)
        events=json_events(run/'client-result-observer.jsonl')
        expected_client=a.expected_client or next((s['local_user']for s in statuses if s.get('local_user') not in (None,'0')),None)
        export(run,a.role if a.role!='baseline' else 'client',target,expected_client,result,collector.samples if collector else [],events,statuses)
        (work/'active.json').unlink()
        if text(work/'cancel.txt').strip()==str(run):(work/'cancel.txt').unlink()
    checks={'clean_exit':result['exit_code']==0 and not result['forced_termination'],'no_error':result['error'] is None,
        'originals_unchanged':not any(result['protected_changes'].values())}
    if a.role!='baseline':
        checks['save_guard']=saved_ok
        checks['development_observers_absent']=not any(tag in last_log for tag in ('[CameraState] CAMERA ', '[UIState] SAMPLE ', '[StateProbe] ', '[ObservationPass] '))
    if a.role=='client':checks['ui_first_failure_absent']=not (run/'client-ui-first-failure.private.json').exists() and not (run/'client-ui-first-failure-io-error.txt').exists()
    if a.role=='client':
        names={e['event']for e in events};checks['hooks_or_draining']=close_ready(events)
        if a.menu_route_regression:
            checks['menu_route_native_roundtrip']='menu_route_identity_selftest_pass' in names
            checks['menu_route_cancel_cleanup']=sum(e['event']=='menu_route_native_push_verified' for e in events)==2 and sum(e['event']=='menu_route_native_pop_verified' for e in events)==2
        checks['menu_route_no_failure']=not any(n.startswith('menu_route_') and n.endswith('_failed') for n in names)
        checks['lookup_observer_installed']='invite_lookup_observer_installed' in names
        checks['lookup_observer_restored']='invite_lookup_observer_restored' in names and 'invite_lookup_restore_failed' not in names
        checks['game_route_observer_installed']='game_route_observer_installed' in names
        checks['game_route_observer_restored']='game_route_observer_restored' in names and 'game_route_restore_failed' not in names
        checks['supervised_exit']=result['close_sent']
        import re
        reuse=re.findall(r'\[DiscoveryReuse\] FINAL passes=(\d+) queries=(\d+) enum_hits=(\d+)',last_log)
        menus=re.findall(r'\[MenuDiscovery\] FINAL shared_enums=(\d+)',last_log)
        counts=re.findall(r'\[ReadinessDiscovery\] FINAL pulses=(\d+) startup=(\d+) shared=(\d+) mutation=(\d+)',last_log)
        checks['fresh_readonly_reuse_observed']=False
        if len(reuse)==1 and len(counts)==1 and len(menus)==1:
            rp,rq,rh=map(int,reuse[0]);p,st,sh,mu=map(int,counts[0]);mn=int(menus[0])
            checks['fresh_readonly_reuse_observed']=p>0 and p==st+sh+mu and rp==st+sh+2*mu and rh==st+2*sh+mu+mn and rq==3*st+4*sh+4*mu+mn and 0<=mn<=p
            checks['readiness_shared_pass_exercised']=sh>0
            checks['menu_shared_discovery_exercised']=mn>0
        checks['runtime_menu_observed']='[RuntimeMenu] SAMPLE ' in last_log
        checks['runtime_menu_no_error']='[RuntimeMenu] ERROR ' not in last_log and '[JoinStoryClient] CORE_ERROR ' not in last_log
        checks['game_user_ready']=game_user_ready(last_log)
        checks['settings_ready']='[StoryCoop] SETTINGS_READY' in last_log
        if a.case=='self-reject':checks['self_rejected']=any(s.get('failure')==5 for s in statuses) and 'deferred_native_invite_released' not in names
        elif a.case=='malformed':checks['invalid_rejected']=any(s.get('failure')==1 for s in statuses)
        elif a.case=='remote':
            health=admission_health(statuses,events)
            checks['admission_connected']=health['connected_observed']
            checks['admission_no_terminal_failure']=health['pass']
        if a.case=='identity':
            checks['wrong_thread_deferred']='DISPATCH_WRONG_THREAD_DEFERRED' in last_log and 'world_wrong_thread' not in names
            checks['dispatch_not_stalled']='lua_dispatch_stalled' not in names
        if a.case!='remote':checks['no_native_join']='deferred_native_invite_released' not in names and not any(n.startswith('join_')for n in names)
    if a.role=='host':
        checks['host_ready']=host_ready
        if a.seconds>=130:
            from host_score import evaluate_run
            checks['preserved_m2a_gate']=evaluate_run(run)['pass']
        if a.seconds>160:
            checks['host_alive_beyond_old_bound']=any(s.get('driver')=='SteamNetDriver'
                and s.get('local_players')==1 and s.get('utc_ms',0)>int((launch_wall+140)*1000)
                for s in collector.samples) if collector else False
    from teardown_score import evaluate as teardown_evaluate
    teardown=teardown_evaluate(run,a.role)
    pkg.write(run/'teardown-gate.json',teardown)
    checks['owned_teardown_observed']=teardown['pass']
    report={'pass':all(checks.values()),'checks':checks,'scope':'CORE_CANDIDATE_SINGLE_ENDPOINT_NOT_STRICT_M2B','remote_multiplayer_validated':False}
    if a.role=='client':report['admission_health']=admission_health(statuses,events)
    pkg.write(run/'portable-gate.json',report);print(json.dumps({'run':str(run),**report}),flush=True)
    return 0 if report['pass'] else 1
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as e:print('FAIL: '+str(e),file=sys.stderr);sys.exit(1)
