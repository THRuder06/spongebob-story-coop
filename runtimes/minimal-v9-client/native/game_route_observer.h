// Passive exact-build boundary tracing. No invocation, result edits or new calls.
// PINE client virtual270 =>761520; virtual2A8 =>39BAE0. Native Join task Tick358470.
using InviteMethod=void(*)(void*,bool,int,void*,void*);
using ClientJoinMethod=void(*)(void*,uint64_t,void*);
static InviteMethod original_invite;
static ClientJoinMethod original_client_join;
static Method original_join_tick;
static bool route_installed;
static void route_record(const char* event,void* self,void* result,int success,int user_index,uint64_t session_name) {
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),vt=0,info=0,info_vt=0;
    uint64_t lobby=0;bool valid=read((uintptr_t)self,vt);
    bool result_valid=result&&read((uintptr_t)result+0x98,info)&&info&&read(info,info_vt)
        &&info_vt==base+0x250a1d0&&read(info+0x48,lobby);
    FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
    AcquireSRWLockExclusive(&lock);FILE* f=nullptr;
    if(!_wfopen_s(&f,log_path,L"ab")&&f){
        fprintf(f,"{\"evidence\":\"RUNTIME_GAME_INVITE_ROUTE\",\"event\":\"%s\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"client_vtable_valid\":%s,\"client_vtable_rva\":\"%llx\",\"native_success_arg\":%d,\"local_user_index\":%d,\"session_name_raw\":\"%llu\",\"session_info_layout_valid\":%s,\"result_lobby\":\"%llu\",\"multiplayer_pass\":false}\n",
            event,GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,
            valid&&vt==base+0x268a110?"true":"false",(unsigned long long)(valid?vt-base:0),success,user_index,
            session_name,result_valid?"true":"false",lobby);fclose(f);
    }ReleaseSRWLockExclusive(&lock);
}
static void game_invite(void* self,bool ok,int index,void* user,void* result) {
    TraceCall lifetime(4);
    route_record("game_invite_enter",self,result,ok?1:0,index,0);
    original_invite(self,ok,index,user,result);
    record("game_invite_returned");
}
static void client_join(void* self,uint64_t name,void* result) {
    TraceCall lifetime(5);
    route_record("session_client_join_enter",self,result,-1,-1,name);
    original_client_join(self,name,result);
    record("session_client_join_returned");
}
static void join_tick(void* self) {
    TraceCall lifetime(6);
    uint64_t before=0,after=0;LONG was_done=0,done=0;
    const bool readable=read((uintptr_t)self+0x20,before)&&read((uintptr_t)self+0x18,was_done);
    if(readable&&!before)record("join_tick_before",self);
    original_join_tick(self); // The engine alone performs its original Steam call.
    if(readable&&read((uintptr_t)self+0x20,after)&&read((uintptr_t)self+0x18,done)
        &&(before!=after||was_done!=done))record("join_tick_changed",self);
}
static bool install_game_route() {
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),a=0,b=0,t=0,neighbor=0;
    if(!read(base+0x268a380,a)||a!=base+0x761520||!read(base+0x268a3b8,b)||b!=base+0x39bae0
        ||!read(base+0x250b2b0,t)||t!=base+0x358470||!read(base+0x268a388,neighbor)||neighbor!=base+0x760da0)return false;
    original_invite=(InviteMethod)a;original_client_join=(ClientJoinMethod)b;original_join_tick=(Method)t;
    if(!exchange((void**)(base+0x268a380),(void*)a,(void*)&game_invite))return false;
    if(!exchange((void**)(base+0x268a3b8),(void*)b,(void*)&client_join)){
        exchange((void**)(base+0x268a380),(void*)&game_invite,(void*)a);return false;
    }
    if(!exchange((void**)(base+0x250b2b0),(void*)t,(void*)&join_tick)){
        exchange((void**)(base+0x268a3b8),(void*)&client_join,(void*)b);
        exchange((void**)(base+0x268a380),(void*)&game_invite,(void*)a);return false;
    }
    route_installed=true;record("game_route_observer_installed");return true;
}
static void restore_game_route() {
    if(!route_installed)return;uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr);
    bool a=exchange((void**)(base+0x268a380),(void*)&game_invite,(void*)original_invite);
    bool b=exchange((void**)(base+0x268a3b8),(void*)&client_join,(void*)original_client_join);
    bool t=exchange((void**)(base+0x250b2b0),(void*)&join_tick,(void*)original_join_tick);
    record(a&&b&&t?"game_route_observer_restored":"game_route_restore_failed");
    if(a&&b&&t)route_installed=false;
}
