"""Ask the live supervisor for a fresh same-lobby ticket. Does not join or launch."""
import argparse,json,time,uuid
from pathlib import Path
import package as pkg

def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);a=p.parse_args()
    c=pkg.load(a.workspace);pkg.validate(c);work=Path(c['work']);active=pkg.read(work/'active.json');run=pkg.plain(active['run'])
    if not run.is_relative_to(work/'runs') or not run.name.endswith('-portable-host') or (run/'result.private.json').exists():raise ValueError('Host not active')
    info=pkg.read(run/'launch.private.json')
    if active['pid']!=info['pid'] or pkg.read(run/'tested-package/manifest.json')!=pkg.read(pkg.BASE/'manifest.json'):raise ValueError('Wrong active package/process')
    live=pkg.read(run/'live-host-latest.private.json')
    if live['pid']!=info['pid']:raise ValueError('Wrong live PID')
    nonce=uuid.uuid4().hex
    req={'schema':'live-host-ticket-request-v1','run':str(run),'pid':info['pid'],'nonce':nonce,'floor_sequence':live['sequence'],'requested_utc_ms':time.time_ns()//1000000}
    path=work/'ticket-request.json'
    temp=work/('ticket-request-'+nonce+'.tmp')
    with temp.open('x',encoding='utf-8') as f:json.dump(req,f)
    temp.rename(path) # Windows rename refuses an existing request; no partial IPC
    end=time.monotonic()+12;receipt=run/'tickets'/nonce/'receipt.private.json'
    while time.monotonic()<end:
        if receipt.exists():
            r=pkg.read(receipt);print(json.dumps(r,indent=2));return 0 if r['status']=='issued' else 1
        if (run/'result.private.json').exists():raise ValueError('Host ended before issuance')
        time.sleep(.2)
    raise TimeoutError('No fresh ticket receipt; preserve request for inspection')
if __name__=='__main__':raise SystemExit(main())
