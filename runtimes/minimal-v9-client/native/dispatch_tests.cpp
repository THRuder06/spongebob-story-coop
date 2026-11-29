#include "dispatch_health.h"
#include <assert.h>
#include <stdio.h>
int main(){
 m2b::DispatchHealth a;assert(!a.expired(0));a.start(100);assert(!a.expired(15099));assert(a.expired(15100));
 assert(a.accept(200));assert(!a.expired(15199));assert(a.expired(15200));
 assert(!a.accept(15200));assert(a.failed);assert(!a.accept(15201));
 m2b::DispatchHealth b;b.start(300);assert(b.expired(299));assert(!b.accept(299));
 m2b::DispatchHealth c;c.start(0);for(unsigned i=0;i<7200;++i)assert(c.accept(i*250));
 assert(!c.failed);puts("PASS dispatch watchdog boundaries, monotonic regression, non-revival, repeated delivery");
}
