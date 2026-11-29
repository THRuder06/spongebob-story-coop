"""Latch the first guard observation in memory; no file reads, writes or policy changes."""
import copy
import time


def first_trigger(existing, error, scope, paths, current_paths, baseline, observed,
                  content_baseline, changed, pid, elapsed):
    if existing is not None:
        return existing
    return {
        'schema': 'storycoop-first-guard-trigger-v1',
        'utc_ns': time.time_ns(), 'elapsed_seconds': elapsed, 'pid': pid,
        'error': error, 'scope': scope, 'changed_paths': list(changed),
        'paths_before': {k:str(v) for k,v in paths.items()},
        'paths_observed': {k:str(v) for k,v in current_paths.items()},
        'metadata_before': copy.deepcopy(baseline),
        'metadata_observed': copy.deepcopy(observed),
        'content_baseline': copy.deepcopy(content_baseline),
        'close_requested_utc_ns': None,
        'limitations': 'Polling observation, not atomic filesystem snapshot. No trigger-time hashes or writer attribution. Content baseline precedes live metadata baseline.'
    }
