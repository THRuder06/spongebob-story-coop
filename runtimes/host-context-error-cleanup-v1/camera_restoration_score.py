"""File-only camera restoration gate; never infers native restoration from exit."""
import json
from pathlib import Path

INSTALL = ('installed_native_owner_fix', 'writer_installed_two_class_slots',
           'owner_resolution_installed_single_call')
RESTORE = ('owner_resolution_restored', 'writer_restored', 'restored')


def evaluate(run):
    checks = {}
    report = {'scope': 'ACTUAL_MOD_CAMERA_RESTORATION_NOT_FULL_ENGINE_CLEANUP',
              'pass': False, 'checks': checks, 'complete_engine_cleanup_proven': False}
    try:
        path = Path(run) / 'host-camera-lifecycle.jsonl'
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('camera_receipt_too_large')
        rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        names = [r['event'] for r in rows]
        checks['installation_observed_once'] = all(names.count(n) == 1 for n in INSTALL)
        checks['restoration_observed_once'] = all(names.count(n) == 1 for n in RESTORE)
        checks['no_native_failure_event'] = not any(n.startswith('failed_') for n in names)
        if not checks['installation_observed_once'] or not checks['restoration_observed_once']:
            raise ValueError('missing_or_duplicate_native_lifecycle_event')
        starts = [names.index(n) for n in INSTALL]
        ends = [names.index(n) for n in RESTORE]
        checks['restore_order_after_installation'] = max(starts) < ends[0] < ends[1] < ends[2]
        thread = rows[starts[0]]['thread']
        checks['same_recorded_owner_thread'] = type(thread) is int and thread > 0 and all(
            type(rows[i]['thread']) is int and rows[i]['thread'] == thread for i in starts + ends)
        report['observed_owner_thread'] = thread
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError) as exc:
        checks['complete_evidence'] = False
        report['error'] = str(exc)
    report['pass'] = bool(checks) and all(checks.values())
    return report
