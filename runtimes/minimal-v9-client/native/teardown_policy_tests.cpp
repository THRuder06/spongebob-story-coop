// OFFLINE pure policy; never calls Steam, a native task, or an injected callback.
#include "teardown_policy.h"
#include <assert.h>
#include <stdio.h>
int main(){
    using namespace m2b;
    for(unsigned i=0;i<=unsigned(Phase::Blocked);++i){auto p=Phase(i);
        assert(delegate_allowed(false,p));
        assert(delegate_allowed(true,p)==(p==Phase::World||p==Phase::Connected));}
    Admission a;assert(a.begin(1,2,3,4,120,100));assert(a.enter(1,2,1,101));assert(a.identity(1,3,true,101));
    a.close(Failure::Cancelled,102);assert(!delegate_allowed(true,a.phase));
    assert(!a.enter(1,2,1,103));assert(!a.identity(1,3,true,103));
    World w={true,true,false,true,1,true,true,true,true,3};assert(!a.world(1,w,103));
    assert(a.phase==Phase::Closing&&a.failure==Failure::Cancelled&&a.cleanup_requests==1);
    a.close(Failure::Cancelled,104);assert(a.cleanup_requests==1);
    a.tick(112);assert(a.phase==Phase::Blocked);assert(!delegate_allowed(true,a.phase));assert(!a.enter(1,2,1,113));
    assert(metadata_allowed(true,true,2,2,2));assert(!metadata_allowed(false,true,2,2,2));
    assert(!metadata_allowed(true,false,2,2,2));assert(!metadata_allowed(true,true,8,2,2));assert(!metadata_allowed(true,true,2,8,2));
    puts("PASS: all7 phase decisions, cancel/timeout non-revival and metadata eligibility. OFFLINE PURE POLICY ONLY; no native callback fabricated.");
}
