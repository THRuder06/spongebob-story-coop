"""Score real bounded writer records; never equate local observation with remote proof."""
import argparse, collections, json, math
from pathlib import Path

def evaluate(run):
    run=Path(run)
    def read(name):return json.loads((run/name).read_text(encoding='utf-8-sig'))
    rows=[json.loads(l) for l in (run/'host-camera-writer.jsonl').read_text().splitlines() if l.strip()]
    lifecycle=[json.loads(l) for l in (run/'host-camera-lifecycle.jsonl').read_text().splitlines() if l.strip()]
    result=read('result.private.json'); gate=read('portable-gate.json')
    counts=collections.Counter(e['event'] for e in lifecycle)
    calls=collections.defaultdict(list)
    for row in rows:calls[row['call']].append(row)
    pairs=[r for r in calls.values() if len(r)==2 and [x['phase'] for x in r]==[0,1]]
    pitch=[r for r in pairs if r[0]['kind']==1]
    arm=[r for r in pairs if r[0]['kind']==2]
    def near(a,b):return math.isfinite(a) and math.isfinite(b) and abs(a-b)<=max(0.005,abs(b)*2e-6)
    pitch_equations=[near(b['additive']-a['additive'],b['cached']) for a,b in pitch]
    active_arm=[(a,b) for a,b in arm if a.get('consume_enabled') is True]
    inactive_arm=[(a,b) for a,b in arm if a.get('consume_enabled') is False]
    arm_equations=[near(b['arm'],a['base_arm']+a['additive']) and near(b['additive'],0) for a,b in active_arm]
    inactive_equations=[near(b['arm'],a['arm']) and near(b['additive'],a['additive']) for a,b in inactive_arm]
    # Ordered same-boom edges; another writer could intervene, so report mismatches
    # instead of claiming an exhaustive writer graph from these two observed methods.
    last_pitch={};edges=[]
    for r in rows:
        if r['kind']==1 and r['phase']==1:last_pitch[r['boom']]=r
        if r['kind']==2 and r['phase']==0 and r['boom'] in last_pitch:
            prior=last_pitch.pop(r['boom'])
            edges.append({'writer_seq':prior['seq'],'consume_seq':r['seq'],
                          'same_additive':near(prior['additive'],r['additive'])})
    cross=[(a,b) for a,b in pitch if a['own_valid'] and a['owner_pawn']!=a['destination_pawn']
           and not near(b['additive'],a['additive'])]
    checks={
        'nonempty':len(rows)>100,'ordered_unique_sequences':all(r['seq']==i+1 for i,r in enumerate(rows)),
        'paired_calls':len(pairs)==len(calls),'valid_snapshots':all(r['valid'] for r in rows),
        'one_owner_thread':len({r['thread'] for r in rows})==1,
        'pitch_observed':bool(pitch),'arm_observed':bool(arm),
        'pitch_caller_pinned':all(a['caller_rva']=='1ad0c93' for a,b in pitch),
        'pitch_continues_chain':all(not b['result'] for a,b in pitch),
        'pitch_contribution_equation':bool(pitch_equations) and all(pitch_equations),
        'arm_consume_reset_equation':bool(arm_equations) and all(arm_equations),
        'arm_branch_observed':len(active_arm)+len(inactive_arm)==len(arm),
        'inactive_arm_passthrough':all(inactive_equations),
        'ordered_writer_consume_edges':bool(edges),
        'hooks_restored':counts['writer_installed_two_class_slots']==counts['writer_restored']==1 and counts['restored']==1,
        'no_native_diagnostic_failure':not any(e['event'].startswith('failed_') for e in lifecycle),
        'clean_exit':result['exit_code']==0 and not result['forced_termination'] and result['close_sent'],
        'protected_files':not any(result['protected_changes'].values()),
        'preserved_launcher_gate':gate['pass'],
    }
    checks.update({
        'owner_resolution_installed_restored':counts['owner_resolution_installed_single_call']==counts['owner_resolution_restored']==1,
        'actual_resolver_attribution':all(b.get('resolver_calls')==1 and b.get('resolved_pawn')==b['owner_pawn']==b['destination_pawn'] and a['destination_pawn']==b['destination_pawn'] for a,b in pitch),
        'owned_boom_destination':all(a['own_valid'] and a['own_boom']==a['boom']==b['boom'] for a,b in pitch),
        'other_index0_boom_unchanged':all(near(a['index0_additive'],b['index0_additive']) and near(a['index0_socket'],b['index0_socket']) for a,b in pitch if a['index0_pawn']!=a['owner_pawn']),
        'socket_consume_reset':all(near(b['socket_out'],a['socket_base']+a['socket']) and near(b['socket'],0) for a,b in active_arm),
        'inactive_socket_passthrough':all(near(a['socket'],b['socket']) and near(a['socket_out'],b['socket_out']) for a,b in inactive_arm),
    })
    return {'scope':'REAL_HOST_OBSERVER_VALIDATION_NOT_REMOTE_FIX','pass':all(checks.values()),'checks':checks,
            'rows':len(rows),'pitch_calls':len(pitch),'arm_calls':len(arm),
            'redirected_calls':sum(b['resolved_pawn']!=b['index0_pawn'] for a,b in pitch),
            'socket_nonzero_pitch_deltas':sum(not near(a['socket'],b['socket']) for a,b in pitch),
            'socket_nonzero_consumes':sum(not near(a['socket'],0) for a,b in active_arm),
            'active_arm_calls':len(active_arm),'inactive_arm_calls':len(inactive_arm),
            'pitch_equation_mismatches':pitch_equations.count(False),'arm_equation_mismatches':arm_equations.count(False),
            'writer_consume_edges':len(edges),'edge_value_mismatches':sum(not e['same_additive'] for e in edges),
            'cross_owner_write_calls':len(cross),'remote_cause_proven':False,
            'callers':dict(collections.Counter(r['caller_rva'] for r in rows)),
            'note':'Cross-owner writes require endpoint identity/connection and phase correlation; normal local writes are expected.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('run',type=Path);a=p.parse_args()
    report=evaluate(a.run);(a.run/'writer-gate.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2));raise SystemExit(0 if report['pass'] else 1)
