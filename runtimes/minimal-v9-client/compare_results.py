"""Compare two endpoint exports with the existing strict M2b acceptance oracle.

This command does not collect, authenticate or manufacture missing telemetry.
"""
import argparse
import json
from pathlib import Path
from acceptance import evaluate

def combine(host, client, evidence='RUNTIME'):
    keys={'schema','role','evidence','attempt','expected','endpoint'}
    for role,item in (('host',host),('client',client)):
        if not isinstance(item,dict) or set(item)!=keys:
            raise ValueError('invalid_endpoint_export')
        if item['schema']!='m2b-endpoint-v1' or item['role']!=role:
            raise ValueError('wrong_schema_or_role')
        if item['evidence']!=evidence or item['endpoint'].get('evidence')!=evidence:
            raise ValueError('evidence_boundary_mismatch')
        if not item['attempt'] or item['endpoint'].get('attempt')!=item['attempt']:
            raise ValueError('endpoint_attempt_mismatch')
    if host['attempt']!=client['attempt'] or host['expected']!=client['expected']:
        raise ValueError('host_client_target_mismatch')
    return {'evidence':evidence,'attempt':host['attempt'],'expected':host['expected'],
            'endpoints':{'host':host['endpoint'],'client':client['endpoint']}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('host',type=Path);p.add_argument('client',type=Path)
    p.add_argument('--simulated',action='store_true')
    p.add_argument('--connection-only',action='store_true',help='Actual connection evidence only; never grants full gameplay QA')
    a=p.parse_args()
    evidence='SIMULATED' if a.simulated else 'RUNTIME'
    try:
        if a.host.resolve()==a.client.resolve():raise ValueError('same_input_file')
        if any(x.stat().st_size>16*1024*1024 for x in (a.host,a.client)):raise ValueError('export_too_large')
        data=combine(json.loads(a.host.read_text(encoding='utf-8')),
                     json.loads(a.client.read_text(encoding='utf-8')),evidence)
        if a.connection_only:
            if a.simulated:raise ValueError('connection-only requires actual runtime exports')
            from endpoints import connection_gate
            report=connection_gate(data)
        else:report=evaluate(data,evidence)
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        report={'gate':'M2B_TWO_PC_TARGETED_JOIN','pass':False,
                'real_multiplayer_pass':False,'error':str(exc)}
    print(json.dumps(report,indent=2))
    return 0 if report['pass'] else 1

if __name__=='__main__':raise SystemExit(main())
