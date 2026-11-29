"""Bounded interactive duration; independent of native initial-admission deadlines."""
CONNECTED_SECONDS = 1800
HARD_CAPS = {'host': 2100, 'client': 1920}

def run_seconds(role, case, interactive, seconds):
    if interactive:raise ValueError('Reconnect candidate requires explicit bounded --seconds')
    maximum=900 if role=='host' else 300
    if not 20 <= seconds <= maximum:
        raise ValueError('Bound must be20..'+str(maximum)+' seconds')
    return seconds

def connected_limit(now, connected_at, interactive):
    if not interactive or connected_at is None:
        return False
    if now < connected_at:
        raise ValueError('Monotonic connected clock regressed')
    return now - connected_at >= CONNECTED_SECONDS
