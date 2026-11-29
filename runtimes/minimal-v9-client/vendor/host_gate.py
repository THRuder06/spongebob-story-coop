"""Host-world gate only. Does not certify a second client, movement, or campaign sync."""
import copy,json,re,sys
from pathlib import Path
def score(r,log,canary):
    rows=re.findall(r'\[M2aHost\] WORLD (.+)',log)
    required=('mode=BP_PINE_GameMode_C','driver=SteamNetDriver','local_players=1 ',
              'possessed=true','server_connection=false','is_server=true','standalone=false','dedicated=false')
    worlds=re.findall(r'scope=active key=World status=controller_and_gameinstance_association value=(\S+)',log)
    allowed={'World_/Game/Maps/MainMenu/MainMenu_P.MainMenu_P',
             'World_/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P.SpongeBobHouse_P'}
    counts=re.findall(r'scope=active key=LocalPlayers.count status=observed value=(\d+)',log)
    checks={
      'clean_exit':r.get('exit_code')==0 and r.get('forced_termination') is False,
      'no_harness_error':r.get('error') is None,
      'protected_scopes_present':set(r.get('protected_changes',{}))>={'original_saved','original_game','steam_app_0'},
      'originals_unchanged':not any(r.get('protected_changes',{}).values()),
      'saved_root_verified':'key=ProjectSavedDirectory status=verified_workspace_path' in log,
      'save_canary_passed':'SAVE_PATH_CANARY positive=true negative=false' in log and canary.get('removed') is True,
      'private_wrapper_called_once':log.count('[M2aHost] CALL ApplySessionOption HostPrivateGame 0 0')==1,
      'private_enum_selected':'[M2aHost] WRAPPER_RETURNED SessionType=1' in log,
      'direct_campaign_route':set(worlds)==allowed and bool(worlds) and worlds[0].endswith('MainMenu_P.MainMenu_P'),
      'native_listen_options':'[M2aHost] CAMPAIGN_TRANSITION_OBSERVED options=?listen?IsLocal=False' in log,
      'lobby_field_restored':'[M2aHost] LOBBY_FIELD_RESTORED' in log,
      'one_local_player':bool(counts) and set(counts)=={'1'},
      'stable_listen_possession':len(rows)>=30 and all(all(k in row for k in required) for row in rows),
      'completion':'sample=110 scope=observer key=stop status=bounded_sampling_complete' in log,
      'no_observer_errors':not any(x in log for x in ('status=FAIL','[M2aHost] ERROR','[M2aHost] FAILURE_CALLBACK','METADATA_ERROR','Error:')),
    }
    return {'gate':'M2A_NATIVE_PRIVATE_HOST_WORLD_ONLY','pass':all(checks.values()),'checks':checks,'world_samples':len(rows),
            'not_tested':['remote client admission','two-PC movement and cameras','campaign transitions','save/resume correctness','complete single-player regression']}
def mutations(r,log,c):
    cases=[]
    for name,old,new in [('standalone','standalone=false','standalone=true'),('driver','driver=SteamNetDriver','driver=null'),
                         ('possession','possessed=true','possessed=false'),('local_player_count','local_players=1 ','local_players=2 '),
                         ('mode','mode=BP_PINE_GameMode_C','mode=BP_MP_DefaultGameMode_C'),('missing_options','options=?listen?IsLocal=False','options=?listen'),
                         ('missing_completion','sample=110 scope=observer key=stop','missing_stop')]:
        assert old in log
        cases.append((name,r,log.replace(old,new),c))
    x=copy.deepcopy(r);x['exit_code']=0xc0000005;cases.append(('crash',x,log,c))
    x=copy.deepcopy(r);x['protected_changes']['original_saved']=['injected-save-change'];cases.append(('original_write',x,log,c))
    cases.append(('missing_canary',r,log,{'removed':False}))
    rejected=[n for n,a,b,c in cases if not score(a,b,c)['pass']]
    assert len(rejected)==len(cases),'invalid host evidence accepted'
    return {'cases':len(cases),'rejected':rejected}
if __name__=='__main__':
    run=Path(sys.argv[1]);r=json.loads((run/'result.private.json').read_text(encoding='utf-8'))
    log=(run/'UE4SS.log').read_text(encoding='utf-8',errors='replace');c=json.loads((run/'canary.private.json').read_text(encoding='utf-8'))
    result=score(r,log,c)
    if result['pass']:result['negative_controls']=mutations(r,log,c)
    (run/'M2a-gate.private.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2));raise SystemExit(not result['pass'])
