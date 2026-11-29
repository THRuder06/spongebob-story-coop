// Monotonic scheduling watchdog, independent of ticket/admission deadlines.
#pragma once
#include <stdint.h>
namespace m2b {
struct DispatchHealth {
    static constexpr uint64_t timeout_ms=15000;
    uint64_t last=0;
    bool started=false,failed=false;
    void start(uint64_t now) {if(!started){started=true;last=now;}}
    bool expired(uint64_t now) const {return started&&(now<last||now-last>=timeout_ms);}
    bool accept(uint64_t now) {
        if(failed||expired(now)){failed=true;return false;}
        start(now);last=now;return true;
    }
};
}
