"""Read-only deployment audit; writes a new receipt in an existing completed run.
Never recovers, deletes markers, restores saves, changes baselines or starts a game.
"""
import argparse, json
from pathlib import Path
import package as pkg
import guard_support as guard

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--run',type=Path,required=True)
    args=parser.parse_args();c=pkg.load(args.workspace);pkg.validate(c)
    work=Path(c['work']);run=pkg.plain(args.run)
    if not run.is_relative_to(work/'runs') or not (run/'result.private.json').is_file():
        raise ValueError('Requires a completed run inside this workspace')
    output=run/'workspace-audit.private.json'
    if output.exists():raise ValueError('Audit already exists; preserve it')
    win=Path(c['dev'])/pkg.REL.parent
    mismatches=[];records=pkg.read(run/'deployment.json')
    for name,record in records.items():
        target=pkg.plain(win/name)
        if not target.is_relative_to(win):raise ValueError('Deployment path escapes copy')
        if record['before']:
            if not target.is_file() or pkg.sha(target)!=record['before_sha256']:mismatches.append(name)
        elif target.exists():mismatches.append(name)
    result={'schema':'workspace-restoration-audit-v1','run':str(run),
            'deployment_entries':len(records),'mismatches':mismatches,
            'active_marker':(work/'active.json').exists(),'cancel_marker':(work/'cancel.txt').exists(),
            'game_pids':guard.gameslot.pids_named(pkg.REL.name),
            'crash_reporter_pids':guard.gameslot.pids_named('CrashReportClient.exe'),
            'originals_written':False,'baselines_rewritten':False}
    result['pass']=not any(result[k] for k in ['mismatches','active_marker','cancel_marker','game_pids','crash_reporter_pids'])
    pkg.write(output,result);print(json.dumps(result,indent=2))
    return 0 if result['pass'] else 1

if __name__=='__main__':raise SystemExit(main())
