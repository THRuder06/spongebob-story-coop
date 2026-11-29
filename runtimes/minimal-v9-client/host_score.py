"""Adapt real portable guard scope names to the unchanged M2a host oracle."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
from host_gate import score,mutations
def evaluate_run(run):
    run=Path(run);r=json.loads((run/'result.private.json').read_text())
    changes=r['protected_changes'];mapping={}
    for i,k in enumerate(sorted(k for k in changes if k.startswith('steam_'))):mapping[k]='steam_app_'+str(i)
    r['protected_changes']={mapping.get(k,k):v for k,v in changes.items()}
    log=(run/'UE4SS.log').read_text(errors='replace');canary=json.loads((run/'canary.private.json').read_text())
    report=score(r,log,canary);report['scope_name_mapping']=mapping
    if report['pass']:report['negative_controls']=mutations(r,log,canary)
    (run/'M2a-gate.private.json').write_text(json.dumps(report,indent=2))
    return report
if __name__=='__main__':
    report=evaluate_run(sys.argv[1]);print(json.dumps(report,indent=2));sys.exit(not report['pass'])
