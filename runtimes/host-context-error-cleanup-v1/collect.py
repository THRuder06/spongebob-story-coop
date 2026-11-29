"""Collect private test evidence only. No upload, saves, or game binaries."""
import argparse,zipfile
from pathlib import Path
from package import plain,sha
p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
run=plain(a.run);out=plain(a.output)
if not (run/'result.private.json').is_file() or not (run/'endpoint.json').is_file():p.error('Not a completed portable run')
if out.exists():p.error('Output exists; preserve it')
allowed=('camera-restoration-gate.json','host-perf-spans.jsonl','host-perf-spans.jsonl.error','acceptance-phases.private.jsonl','phase-endpoint.json','teardown-gate.json','client-teardown.jsonl','client-teardown-io-error.txt','host-metadata-lifetime.jsonl','host-metadata-lifetime-io-error.txt','host-player-classification.private.jsonl','host-camera-writer.jsonl','host-ui-input-failure.json','writer-gate.json','camera-phase.private.jsonl','workspace-audit.private.json','host-camera-lifecycle.jsonl','host-result-observer.jsonl','exception.private.txt','workspace-saved-before.private.json','steam-cache-guard.private.json','before.private.json','guard-baseline.private.json','guard-first-trigger.private.json',
    'guard-final.private.json','stdout.txt','stderr.txt','endpoint.json','result.private.json','portable-gate.json','UE4SS.log','worlds.private.jsonl',
    'processes.private.jsonl','client-result-observer.jsonl','client-client-status.json','host-capture.stdout',
    'native-api-response.private.json','verified-host-target.private.json',
    'launch.private.json','request-binding.private.json','deployment.json','canary.private.json')
with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
    for n in allowed:
        f=plain(run/n)
        if f.is_file():z.write(f,n)
    # Freeze only the code manifest and its pinned entries; never collect backups/saves.
    from package import read
    frozen=plain(run/'tested-package')
    manifest=read(frozen/'manifest.json')
    z.write(frozen/'manifest.json','tested-package/manifest.json')
    for name,h in manifest['files'].items():
        f=plain(frozen/name)
        if not f.is_relative_to(frozen) or sha(f)!=h:raise ValueError('Frozen input mismatch')
        z.write(f,'tested-package/'+name)
out.with_suffix(out.suffix+'.sha256').write_text(sha(out)+'  '+out.name+'\n')
print('Collected private logs (Steam IDs and local paths). Share only with your test partner: '+str(out))
