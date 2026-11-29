"""Strict future two-PC telemetry oracle. Missing evidence never counts as success.
This evaluates telemetry; it is not a telemetry collector or a network simulator.
"""
import argparse
import json
import math
from pathlib import Path

MAP = '/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P'
PHASES = ('baseline', 'host_moves', 'client_moves', 'host_camera', 'client_camera')


def distance(a, b):
    if not (isinstance(a, list) and isinstance(b, list) and len(a) == len(b) == 3):
        raise ValueError('missing position')
    if not all(type(x) in (float, int) and math.isfinite(x) for x in a + b):
        raise ValueError('invalid position')
    return math.sqrt(sum((x-y)**2 for x, y in zip(a, b)))


def evaluate(data, required_evidence='RUNTIME'):
    """Requires two independent endpoint records, plus server-side player ownership.
    IDs must be canonical identities from the native adapter, not display names.
    Process-local UObject addresses must never be compared across computers.
    """
    checks = {}
    try:
        expected = data['expected']
        hid, cid, sid = (expected[k] for k in ('host_id', 'client_id', 'session_id'))
        checks['distinct_expected_players'] = bool(hid and cid and sid and hid != cid)
        checks['evidence_boundary'] = data['evidence'] == required_evidence
        endpoints = data['endpoints']
        checks['two_endpoints'] = set(endpoints) == {'host', 'client'}
        checks['two_physical_pcs'] = endpoints['host']['machine_id'] != endpoints['client']['machine_id']
        checks['same_attempt'] = all(endpoints[k]['attempt'] == data['attempt'] for k in ('host', 'client'))
        for role, own_id in [('host', hid), ('client', cid)]:
            e = endpoints[role]
            checks[role+'_provenance'] = e['evidence'] == required_evidence and e['native_identity_verified'] is True
            checks[role+'_clean_run'] = e['exit_code'] == 0 and e['forced_termination'] is False and e['protected_unchanged'] is True
            samples = e['samples']
            checks[role+'_phases'] = len(samples) == len(PHASES) and tuple(x['phase'] for x in samples) == PHASES
            checks[role+'_world'] = all(
                s['map'] == MAP and s['session_id'] == sid and s['host_id'] == hid
                and s['local_id'] == own_id and s['local_players'] == 1
                and s['driver'] == 'SteamNetDriver' and s['standalone'] is False
                and s['dedicated'] is False and s['is_server'] is (role == 'host')
                and s['server_connection'] is (role == 'client')
                and s['client_connections'] == (1 if role == 'host' else 0)
                for s in samples)
            checks[role+'_ownership'] = all(
                s['controller_player_id'] == own_id and s['pawn_controller_id'] == s['controller_id']
                and s['camera_controller_id'] == s['controller_id']
                and s['input_controller_id'] == s['controller_id']
                and bool(s['controller_id']) and bool(s['pawn_id']) and bool(s['camera_id'])
                and s['input_enabled'] is True for s in samples)
            checks[role+'_finite_camera'] = all(type(s['camera_yaw']) in (int, float) and math.isfinite(s['camera_yaw']) for s in samples)
        hs, cs = endpoints['host']['samples'], endpoints['client']['samples']
        checks['server_two_player_identities'] = all(
            len(s['players']) == 2 and {p['id'] for p in s['players']} == {hid, cid}
            and len({p['controller_id'] for p in s['players']}) == 2
            and len({p['pawn_id'] for p in s['players']}) == 2
            and all(p['pawn_controller_id'] == p['controller_id'] and p['id'] == p['controller_player_id']
                    and bool(p['pawn_id']) and bool(p['controller_id']) for p in s['players'])
            for s in hs)
        checks['host_movement_independent'] = distance(hs[0]['position'], hs[1]['position']) >= 50 and distance(cs[0]['position'], cs[1]['position']) <= 5
        checks['client_movement_independent'] = distance(cs[1]['position'], cs[2]['position']) >= 50 and distance(hs[1]['position'], hs[2]['position']) <= 5
        checks['remote_positions_replicated'] = all(
            distance(h['remote_position'], c['position']) <= 5 and distance(c['remote_position'], h['position']) <= 5
            for h, c in zip(hs, cs))
        checks['host_camera_independent'] = abs(hs[3]['camera_yaw']-hs[2]['camera_yaw']) >= 10 and abs(cs[3]['camera_yaw']-cs[2]['camera_yaw']) <= 1
        checks['client_camera_independent'] = abs(cs[4]['camera_yaw']-cs[3]['camera_yaw']) >= 10 and abs(hs[4]['camera_yaw']-hs[3]['camera_yaw']) <= 1
        checks['disconnect_and_cleanup'] = all(
            endpoints[k]['cleanup']['connection_closed'] is True
            and endpoints[k]['cleanup']['owned_delegates_remaining'] == 0
            and endpoints[k]['cleanup']['owned_pending_results'] == 0
            and endpoints[k]['cleanup']['session_removed'] is True
            and endpoints[k]['cleanup']['late_success_rejected'] is True
            for k in ('host', 'client'))
    except (KeyError, TypeError, ValueError, IndexError):
        checks['complete_well_formed_evidence'] = False
    if required_evidence == 'RUNTIME':
        from admission_health import summarize
        client=data.get('endpoints',{}).get('client',{})
        checks['native_admission_no_terminal_failure']=summarize(client.get('admission_statuses',[]),client.get('native_task_events',[]))['pass']
    passed = bool(checks) and all(checks.values())
    return {'gate': 'M2B_TWO_PC_TARGETED_JOIN', 'evidence': required_evidence, 'pass': passed,
            'real_multiplayer_pass': passed and required_evidence == 'RUNTIME', 'checks': checks}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('telemetry', type=Path)
    parser.add_argument('--simulated', action='store_true', help='Only for oracle fixture tests; never awards real multiplayer pass')
    args = parser.parse_args()
    report = evaluate(json.loads(args.telemetry.read_text(encoding='utf-8')), 'SIMULATED' if args.simulated else 'RUNTIME')
    print(json.dumps(report, indent=2))
    raise SystemExit(not report['pass'])
