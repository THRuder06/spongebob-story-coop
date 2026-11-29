#include "owner_policy.h"
#include <assert.h>
#include <stdio.h>
int main(){
    assert(may_bind_owner(1,1,0,true,true,true,1,0));
    assert(!may_bind_owner(0,0,0,true,true,true,1,0));
    assert(!may_bind_owner(1,2,0,true,true,true,1,0));
    assert(!may_bind_owner(1,1,2,true,true,true,1,0));
    assert(!may_bind_owner(1,1,0,false,true,true,1,0));
    assert(!may_bind_owner(1,1,0,true,false,true,1,0));
    assert(!may_bind_owner(1,1,0,true,true,false,1,0));
    assert(!may_bind_owner(1,1,0,true,true,true,2,0));
    assert(!may_bind_owner(1,1,0,true,true,true,1,1));
    puts("9/9 OFFLINE owner-binding policy assertions; no native runtime simulated.");
}
