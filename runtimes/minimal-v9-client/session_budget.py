"""Bounded interactive duration; independent of native initial-admission deadlines."""
CONNECTED_SECONDS = 1800
HARD_CAPS = {'host': 2100, 'client': 1920}

def run_seconds(role, case, interactive, seconds):
    if interactive:
        if role not in HARD_CAPS or (role == 'client' and case != 'remote'):
            raise ValueError('30-minute mode requires native host or exact-target remote client')
        if seconds != 240:
            raise ValueError('Omit --seconds with --interactive-30m')
        return HARD_CAPS[role]
    if not 20 <= seconds <= 900:
        raise ValueError('Diagnostic bound must be20..900 seconds')
    return seconds

def connected_limit(now, connected_at, interactive):
    if not interactive or connected_at is None:
        return False
    if now < connected_at:
        raise ValueError('Monotonic connected clock regressed')
    return now - connected_at >= CONNECTED_SECONDS
