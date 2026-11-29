"""Request supervised shutdown of the current installation's exact active run."""
import argparse
from pathlib import Path
from package import load,read,plain
p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);a=p.parse_args()
c=load(a.workspace);work=Path(c['work']);active=read(work/'active.json');run=plain(active['run'])
if not run.is_relative_to(work/'runs'):p.error('Active run outside installation')
marker=work/'cancel.txt'
if marker.exists():p.error('Cancellation already exists; preserve it')
marker.write_text(str(run)+'\n');print('Supervised cancellation requested')
