"""Record an explicit HOST-local QPC phase marker; never controls the game."""
import argparse,ctypes,datetime,json
from pathlib import Path

def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',required=True,type=Path)
    p.add_argument('--label',required=True,choices=['far-still','pc2-pitch-up','pc2-pitch-down','pc2-pitch-neutral','client-cancel','host-post-disconnect'])
    a=p.parse_args();work=a.workspace.resolve()
    active=json.loads((work/'active.json').read_text());run=Path(active['run']).resolve()
    if not run.is_relative_to(work/'runs') or not run.name.endswith('-portable-host'):raise ValueError('Expected active host run')
    manifest=json.loads((run/'tested-package/manifest.json').read_text())
    if manifest.get('diagnostic')!='CameraOwnerScopeFix-v1':raise ValueError('Wrong active observer')
    if (run/'result.private.json').exists():raise ValueError('Host already finished')
    q=ctypes.c_longlong();f=ctypes.c_longlong();k=ctypes.WinDLL('kernel32',use_last_error=True)
    if not k.QueryPerformanceCounter(ctypes.byref(q)) or not k.QueryPerformanceFrequency(ctypes.byref(f)):raise OSError('QPC unavailable')
    row={'label':a.label,'qpc':q.value,'qpc_frequency':f.value,'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'source':'USER_MARKED_HOST_PHASE_NOT_AUTOMATED_PC2_ACTION','cross_pc_clocks_synchronized':False}
    with (run/'camera-phase.private.jsonl').open('a',encoding='utf-8') as out:out.write(json.dumps(row)+'\n')
    print(json.dumps(row))

if __name__=='__main__':main()
