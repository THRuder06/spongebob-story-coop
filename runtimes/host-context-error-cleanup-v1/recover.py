"""Restore a stopped interrupted run only. Never kill processes or restore originals."""
import argparse,os,shutil,uuid
from pathlib import Path
import package as pkg
p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);a=p.parse_args()
c=pkg.load(a.workspace);work=Path(c['work']);win=Path(c['dev'])/pkg.REL.parent
os.environ['GAMESLOT_DIR']=str(work/'portable-gameslot')
import guard_support as guard
if guard.gameslot.pids_named(pkg.REL.name):p.error('Game exists. Recovery refuses to close or alter it')
active=pkg.read(work/'active.json');run=pkg.plain(active['run'])
if not run.is_relative_to(work/'runs'):p.error('Invalid active run')
from runtime import Deployment
from recovery_checks import already_restored
d=Deployment(win,run);d.records=pkg.read(run/'deployment.json')
for rel,r in d.records.items():
    expected=run/'deployment-before'/rel
    if r['before'] and pkg.plain(r['before'])!=pkg.plain(expected):p.error('Backup path mismatch')
# Validate original scopes before changing any development files or markers.
before=pkg.read(run/'before.private.json')
for key,path in before['paths'].items():
    after=guard.inventory(Path(path),key!='original_game')
    if guard.changes(before['protected'][key],after,key!='original_game'):p.error('Originals changed: '+key+'; no original restoration performed')
if (run/'recovery.json').exists():p.error('Existing recovery receipt; preserve for review')
restored_before_recovery=already_restored(win,run,d.records)
if not restored_before_recovery:d.restore()
for folder,names in [('JoinStoryClient',['result-observer.jsonl','client-request.txt','client-request.txt.tmp','client-status.json','client-status.json.tmp','cancel.txt','world-sample.txt','ui-input-sample.txt']),
                     ('M2bNativeBridge',['request.txt','response.json','response.json.tmp','audit-ready.txt','audit-complete.txt','result-observer.jsonl','camera-lifecycle.jsonl','camera-stop.txt','ui-input-sample.txt'])]:
    for n in names:
        path=pkg.plain(win/'Mods'/folder/n)
        if not path.is_relative_to(win):p.error('Invalid IPC path')
        if path.exists():
            dest=run/('recovered-'+uuid.uuid4().hex+'-'+n);shutil.copy2(path,dest);path.unlink()
canary=Path(c['profile'])/'Saved/SaveGames/M1aPathProbe_6c2a9d57.sav'
if canary.exists():
    if canary.read_bytes()!=b'M1a read-only existence probe. Not a game save.\n':p.error('Canary changed; preserve for review')
    canary.unlink()
before=pkg.read(run/'before.private.json')
for key,path in before['paths'].items():
    after=guard.inventory(Path(path),key!='original_game')
    if guard.changes(before['protected'][key],after,key!='original_game'):p.error('Originals changed: '+key+'; no original restoration performed')
if (work/'cancel.txt').exists():
    if (work/'cancel.txt').read_text().strip()!=str(run):p.error('Unknown cancellation marker')
    (work/'cancel.txt').unlink()
if active.get('owner'):guard.gameslot.release(active['owner'])
pkg.write(run/'recovery.json',{'deployment_restored':True,'already_restored_before_recovery':restored_before_recovery,'originals_unchanged':True,'game_was_stopped':True})
(work/'active.json').unlink();print('RECOVERED; all evidence and backups retained')
