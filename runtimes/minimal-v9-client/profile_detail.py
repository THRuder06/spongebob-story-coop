"""Decode bounded QPC evidence. Never calls game code or infers GPU presentation."""
from pathlib import Path
import argparse,json,struct,statistics,math
HEADER=struct.Struct('<8sIIqIIII');SPAN=struct.Struct('<qqII')
def stats(xs):
 xs=sorted(xs)
 return {'n':len(xs),'median':statistics.median(xs),'p95':xs[math.ceil(.95*len(xs))-1],'p99':xs[math.ceil(.99*len(xs))-1],'max':xs[-1]}if xs else None
def validate(run,write=True):
 run=Path(run);p=run/'client-profile-detail.bin'
 try:
  b=p.read_bytes();magic,pid,owner,f,n,m,failed,reserved=HEADER.unpack_from(b)
  assert magic==b'M2BPRF2\0' and f>0 and owner>0 and failed==reserved==0
  assert 1<n<=65536 and 0<m<=32768 and len(b)==HEADER.size+n*8+m*SPAN.size
  assert not (run/'client-profile-detail-io-error.txt').exists()
  launch=json.loads((run/'launch.private.json').read_text());assert pid==launch['pid']
  labels=json.loads((run/'tested-package/profile-labels.json').read_text())['labels']
  ticks=list(struct.unpack_from('<'+'q'*n,b,HEADER.size));assert all(y>x for x,y in zip(ticks,ticks[1:]))
  spans=[SPAN.unpack_from(b,HEADER.size+n*8+i*SPAN.size)for i in range(m)]
  assert all(0<=a<=z and tag<len(labels) and thread==owner for a,z,tag,thread in spans)
  td=json.loads((run/'client-teardown.jsonl').read_text().splitlines()[-1])
  assert td['owner_thread']==owner and td['entered'][7]==td['returned'][7]==n and td['in_flight']==[0]*8
  agg=[json.loads(x)for x in (run/'client-tick-gaps.jsonl').read_text().splitlines()];h=agg.pop(0)
  assert not h['failed'] and sum(r['ticks']for r in agg)==n
  assert sum(r['sum_gap']for r in agg)==ticks[-1]-ticks[0]
  cutoff=ticks[0]+30*f;gaps=[(x,y,(y-x)*1000/f)for x,y in zip(ticks,ticks[1:])]
  steady=[g for g in gaps if g[0]>=cutoff]
  durations={label:stats([(z-a)*1000/f for a,z,tag,t in spans if labels[tag]==label and a>=cutoff])for label in labels}
  long=[]
  for x,y,ms in steady:
   if ms<100:continue
   clipped=sorted((max(a,x),min(z,y))for a,z,tag,t in spans if a<y and z>x)
   merged=[]
   for a,z in clipped:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(z,merged[-1][1]))
    else:merged.append((a,z))
   long.append({'start_relative_s':(x-ticks[0])/f,'gap_ms':ms,'profiled_union_ms':sum(z-a for a,z in merged)*1000/f,
    'labels':sorted({labels[tag]for a,z,tag,t in spans if a<y and z>x})})
  r={'pass':True,'scope':'ACTUAL_NATIVE_TICK_AND_LOCAL_COMPONENT_TIMES_NOT_PRESENTED_FRAMES','pid':pid,'thread':owner,'frequency':f,
   'ticks':n,'spans':m,'duration_seconds':(ticks[-1]-ticks[0])/f,'all_gaps_ms':stats([g[2]for g in gaps]),
   'after30s_gaps_ms':stats([g[2]for g in steady]),'after30s_components_ms':{k:v for k,v in durations.items()if v},'long_gaps_after30s':long,
   'long_gap_period_seconds':stats([y['start_relative_s']-x['start_relative_s']for x,y in zip(long,long[1:])]),
   'unmapped_lookup_spans':sum(labels[tag].startswith('unmapped_')for a,z,tag,t in spans)}
 except (OSError,ValueError,KeyError,AssertionError,struct.error) as e:r={'pass':False,'error':type(e).__name__+': '+str(e)}
 if write:(run/'profile-detail-summary.private.json').write_text(json.dumps(r,indent=2)+'\n')
 return r
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('run',type=Path);a=p.parse_args();r=validate(a.run);print(json.dumps(r,indent=2));raise SystemExit(0 if r['pass']else 1)
