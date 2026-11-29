// Passive observation of the engine-owned startup invitation dispatcher.
// Exact executable hash is enforced by the guarded runner. No pending writes.
#pragma once
static void tick_observe() {}
static void tick_finish(const wchar_t*) {}
using OnlineTick=bool(*)(void*,float);
static OnlineTick original_online_tick;
static void** online_tick_slot;
static volatile LONG watch_active;
static LONG watch_samples;
static DWORD last_watch_ms;
static void startup_sample(void* self) {
    if(!InterlockedCompareExchange(&watch_active,0,0))return;
    DWORD now=GetTickCount();
    if(watch_samples>2 && DWORD(now-last_watch_ms)<1000)return;
    last_watch_ms=now;++watch_samples;
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),session=0,vt=0,back=0,list=0;
    int pending=-1,count=-1,capacity=-1,bound=0,named=-1;uint64_t lobby=0;
    bool valid=read((uintptr_t)self+0xe0,session)&&session
        &&read(session,vt)&&vt==base+0x250ada8
        &&read(session+0x1a0,back)&&back==(uintptr_t)self
        &&read(session+0x218,pending)&&read(session+0x238,lobby)
        &&read(session+0x128,list)&&read(session+0x130,count)
        &&read(session+0x134,capacity)&&count>=0&&count<=capacity&&capacity<=64
        &&read(session+0x1e0,named)&&named>=0&&named<=8;
    if(valid && count && !list)valid=false;
    if(valid)for(int i=0;i<count;++i){uintptr_t instance=0;int size=0;
        if(!read(list+16*i,instance)||!read(list+16*i+8,size)||size<0){valid=false;break;}
        if(instance&&size>0)++bound;
    }
    // Observe the positive adapter's remaining preconditions even while no
    // request exists. This is read-only evidence, never permission to release.
    uintptr_t uid=0,search=0;
    const bool uid_valid=valid&&read(session+0x220,uid)&&uid==base+0x250a120;
    const bool search_readable=valid&&read(session+0x208,search);
    const bool dispatch_ready=uid_valid&&search_readable&&!search&&pending==0
        &&lobby==0&&named==0&&bound>0;
    FILETIME clock;GetSystemTimeAsFileTime(&clock);ULARGE_INTEGER utc;utc.LowPart=clock.dwLowDateTime;utc.HighPart=clock.dwHighDateTime;
    const uint64_t utc_ms=(utc.QuadPart-116444736000000000ULL)/10000;
    AcquireSRWLockExclusive(&lock);
    FILE* f=nullptr;if(!_wfopen_s(&f,log_path,L"ab")&&f){
        fprintf(f,"{\"evidence\":\"RUNTIME_STARTUP_DISPATCH\",\"event\":\"startup_tick_before\",\"pid\":%lu,\"thread\":%lu,\"sample\":%ld,\"utc_ms\":%llu,\"layout_valid\":%s,\"pending_kind\":%d,\"pending_lobby\":\"%llu\",\"delegate_entries\":%d,\"bound_delegates\":%d,\"named_sessions\":%d,\"pending_writes\":0,\"multiplayer_pass\":false}\n",
            GetCurrentProcessId(),GetCurrentThreadId(),watch_samples,utc_ms,valid?"true":"false",pending,lobby,count,bound,named);
        fprintf(f,"{\"evidence\":\"RUNTIME_STARTUP_PRECONDITIONS\",\"event\":\"startup_preconditions\",\"pid\":%lu,\"thread\":%lu,\"sample\":%ld,\"utc_ms\":%llu,\"embedded_uid_valid\":%s,\"search_readable\":%s,\"search_empty\":%s,\"dispatch_ready\":%s,\"pending_writes\":0,\"multiplayer_pass\":false}\n",
            GetCurrentProcessId(),GetCurrentThreadId(),watch_samples,utc_ms,uid_valid?"true":"false",
            search_readable?"true":"false",search_readable&&!search?"true":"false",dispatch_ready?"true":"false");
        fclose(f);
    }ReleaseSRWLockExclusive(&lock);
}
static bool watched_online_tick(void* self,float delta){
    TraceCall lifetime(7);tick_observe();LONG before=watch_samples;
    startup_sample(self);
    deferred_before_tick(self);
    bool result=original_online_tick(self,delta); // Preserve arguments, result and call count.
    if(before!=watch_samples)teardown_snapshot("tick_after_forward");
    return result;
}
static bool install_startup_watch(){
    auto base=(uintptr_t)GetModuleHandleW(nullptr);uintptr_t function=0,neighbor=0;
    online_tick_slot=(void**)(base+0x2509d70);
    if(!read((uintptr_t)online_tick_slot,function)||function!=base+0x35a830
        ||!read(base+0x2509d78,neighbor)||neighbor!=base+0x3400c0)return false;
    original_online_tick=(OnlineTick)function;
    InterlockedExchange(&watch_active,1);
    if(!exchange(online_tick_slot,(void*)function,(void*)&watched_online_tick)){
        InterlockedExchange(&watch_active,0);return false;
    }
    record("startup_watch_installed");return true;
}
static void cancel_startup_watch(){
    if(InterlockedExchange(&watch_active,0))
        record(exchange(online_tick_slot,(void*)&watched_online_tick,(void*)original_online_tick)
            ?"startup_watch_restored":"startup_watch_restore_failed");
    tick_finish(log_path);
}
