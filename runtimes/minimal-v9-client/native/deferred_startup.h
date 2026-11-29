// Exact-build adapter to the existing +connect_lobby pending-invitation path.
// Called on the engine's own subsystem Tick BEFORE forwarding the original.
// No new JoinLobby call, event allocation, search result or custom transport.
#pragma once
#include "dispatch_health.h"
static bool released;
static volatile LONG deferred_thread;
static m2b::DispatchHealth dispatch_health;
static void deferred_before_tick(void* self){
    if(!deferred_enabled||finished)return;
    InterlockedCompareExchange(&deferred_thread,(LONG)GetCurrentThreadId(),0);
    if((DWORD)InterlockedCompareExchange(&deferred_thread,0,0)!=GetCurrentThreadId()){
        admission.invalid_request();record("deferred_wrong_thread");return;
    }
    const uint64_t clock=GetTickCount64();
    dispatch_health.start(clock);
    if(dispatch_health.failed||dispatch_health.expired(clock)){
        if(!dispatch_health.failed){record("lua_dispatch_stalled");dispatch_health.failed=true;}
        if(admission.guard.phase==m2b::Phase::Idle){
            admission.guard.phase=m2b::Phase::Blocked;
            admission.guard.failure=m2b::Failure::Timeout;
        }else admission.guard.close(m2b::Failure::Timeout,(uint64_t)time(nullptr));
        admission.write_status();return;
    }
    admission.tick();
    if(released||admission.guard.phase!=m2b::Phase::Admission)return;
    uint64_t now=(uint64_t)time(nullptr);
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),s=0,vt=0,back=0,uid=0,search=0,list=0;
    uint64_t old_lobby=0;int kind=-1,named=-1,count=-1,capacity=-1,bound=0;
    bool valid=installed&&InterlockedCompareExchange(&observing,0,0)
        &&read((uintptr_t)self+0xe0,s)&&s&&read(s,vt)&&vt==base+0x250ada8
        &&read(s+0x1a0,back)&&back==(uintptr_t)self
        &&read(s+0x220,uid)&&uid==base+0x250a120
        &&read(s+0x218,kind)&&read(s+0x238,old_lobby)
        &&read(s+0x1e0,named)&&read(s+0x208,search)
        &&read(s+0x128,list)&&read(s+0x130,count)&&read(s+0x134,capacity)
        &&count>=0&&count<=capacity&&capacity<=64;
    if(!valid||kind!=0||old_lobby!=0||named!=0||search!=0){
        admission.guard.close(m2b::Failure::InvalidTarget,now);admission.write_status();
        record("deferred_busy_or_layout_rejected");return;
    }
    if(count&&!list){admission.invalid_request();return;}
    for(int i=0;i<count;++i){uintptr_t instance=0;int size=0;
        if(!read(list+16*i,instance)||!read(list+16*i+8,size)||size<0){admission.invalid_request();return;}
        if(instance&&size>0)++bound;
    }
    if(!bound)return; // Native dispatcher waits too. Admission timeout stays armed.
    // Parser stores kind1 at+218, lobby scalar in existing FUniqueNetIdSteam+220.
    // Publish ID first on the consumer thread; never replace another invitation.
    if(InterlockedCompareExchange64((volatile LONG64*)(s+0x238),(LONG64)admission.guard.lobby,0)!=0){
        admission.invalid_request();record("deferred_lobby_collision");return;
    }
    if(InterlockedCompareExchange((volatile LONG*)(s+0x218),1,0)!=0){
        InterlockedCompareExchange64((volatile LONG64*)(s+0x238),0,(LONG64)admission.guard.lobby);
        admission.invalid_request();record("deferred_kind_collision");return;
    }
    released=true;record("deferred_native_invite_released");
}
