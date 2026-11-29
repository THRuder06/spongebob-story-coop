"""Data-only preparation of a native startup invite. Never launches anything.

The game contains a +connect_lobby route into its native invite machinery. Lobby
host-side ownership/callback evidence can now be attached. Plans remain
non-executable until client admission and post-admission checks are implemented.
"""
import argparse
import json
import re
import time
from pathlib import Path

APP = '969990'
BUILD = '5916469'


def decimal_id(value):
    # Preserve IDs as strings; no floating point, URI decoding or shell parsing.
    if not isinstance(value, str) or not re.fullmatch(r'[1-9][0-9]{0,18}', value):
        raise ValueError('noncanonical_decimal_id')
    if int(value) > 2**63-1:
        raise ValueError('id_outside_native_positive_int64')
    return value


def parse_target(text, *, expected_host, now):
    if not isinstance(text, str) or len(text.encode('utf-8')) > 2048:
        raise ValueError('oversized_target')
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError('duplicate_key')
            result[k] = v
        return result
    t = json.loads(text, object_pairs_hook=unique)
    keys = {'schema', 'app_id', 'build_id', 'host_id', 'lobby_id', 'expires_at', 'request_id'}
    if not isinstance(t, dict) or set(t) != keys:
        raise ValueError('unexpected_schema')
    if t['schema'] != 'm2b-target-v1' or t['app_id'] != APP or t['build_id'] != BUILD:
        raise ValueError('game_or_build_mismatch')
    decimal_id(t['host_id']); decimal_id(t['lobby_id']); decimal_id(expected_host)
    if t['host_id'] != expected_host:
        raise ValueError('unexpected_host')
    if type(now) is not int or type(t['expires_at']) is not int or not now < t['expires_at'] <= now+300:
        raise ValueError('invalid_expiry')
    if not isinstance(t['request_id'], str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,64}', t['request_id']):
        raise ValueError('invalid_request_id')
    return t


def prepare(t, *, opt_in=False):
    if opt_in is not True:
        raise ValueError('explicit_opt_in_required')
    lobby = decimal_id(t['lobby_id'])
    return {'status': 'PREPARED_NATIVE_VALIDATION_MISSING', 'executable': False,
            'native_arguments': ['+connect_lobby', lobby], 'expected_host': t['host_id'],
            'request_id': t['request_id'], 'unconstrained_search': False,
            'blocker': 'native_lobby_owner_validation_and_callback_observation_missing',
            'warning': 'A matching host field is caller intent, not native ownership evidence.'}


def prepare_verified(text, receipt, *, expected_host, now, opt_in=False):
    """Host-side observation receipt, not a signed credential or client validation."""
    t = parse_target(text, expected_host=expected_host, now=now)
    result = prepare(t, opt_in=opt_in)
    if (receipt.get('status') != 'own_host_verified_callback'
            or receipt.get('evidence') != 'RUNTIME_STEAM_API'
            or receipt.get('lobby_id') != t['lobby_id']
            or receipt.get('owner_id') != t['host_id']
            or receipt.get('local_user_id') != t['host_id']
            or type(receipt.get('members')) is not int or receipt['members'] != 1
            or t['request_id'] != 'host-'+str(receipt.get('request'))):
        raise ValueError('native_host_receipt_mismatch')
    result.update(status='PREPARED_HOST_VERIFIED_CLIENT_UNTESTED',
                  blocker='remote_admission_and_client_owner_revalidation_unimplemented',
                  expires_at=t['expires_at'],
                  warning='Local host receipt is not signed. Revalidate owner after native lobby admission; requires a distinct licensed client.')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('ticket', type=Path)
    p.add_argument('--expected-host', required=True)
    p.add_argument('--opt-in', action='store_true')
    a = p.parse_args()
    if a.ticket.stat().st_size > 2048:
        p.error('oversized target file')
    try:
        result = prepare(parse_target(a.ticket.read_text(encoding='utf-8'),
                                     expected_host=a.expected_host, now=int(time.time())), opt_in=a.opt_in)
    except (ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))
    print(json.dumps(result, indent=2))
    return 2  # Deliberate blocker; not a launch/success exit code.


if __name__ == '__main__':
    raise SystemExit(main())
