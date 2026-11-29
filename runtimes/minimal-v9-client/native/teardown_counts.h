// Counts wrapper execution, not destruction of engine-owned tasks/results.
#pragma once
#include "teardown_policy.h"
static volatile LONG td_entered[8],td_returned[8],td_active[8];
static volatile LONG td_forwarded,td_denied,td_late_success_denied;
struct TraceCall {
    unsigned i;
    explicit TraceCall(unsigned n):i(n){InterlockedIncrement(&td_entered[i]);InterlockedIncrement(&td_active[i]);}
    ~TraceCall(){InterlockedIncrement(&td_returned[i]);InterlockedDecrement(&td_active[i]);}
};
static void teardown_snapshot(const char* event);
