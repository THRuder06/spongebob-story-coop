"""Report historical connection separately from terminal admission failures."""
FATAL_EVENTS=frozenset({'world_wrong_thread','deferred_wrong_thread',
                       'world_snapshot_rejected','lua_dispatch_stalled'})

def summarize(statuses,events):
    connected=any(s.get('phase')==3 and s.get('failure')==0 for s in statuses)
    failures=[s for s in statuses if s.get('phase')==6 or s.get('failure') not in (0,8)]
    fatal=sorted({e.get('event') for e in events}&FATAL_EVENTS)
    last=statuses[-1] if statuses else {}
    terminal_ok=(last.get('phase')==3 and last.get('failure')==0) or (
        last.get('phase') in (4,5) and last.get('failure')==8)
    return {'connected_observed':connected,'terminal_ok':terminal_ok,
            'failure_statuses':failures,'fatal_events':fatal,
            'pass':connected and terminal_ok and not failures and not fatal}
