// Exact-build passive observation before JoinLobby. No search/result mutation.
// Verified vtable250B388 slots10/18 and layouts from pinned executable disassembly.
static Method lookup_finalize_original,lookup_delegates_original;
static bool lookup_installed;
static void lookup_record(const char* event,void* self) {
    uintptr_t p=(uintptr_t)self,search=0,targets=0;
    LONG done=-1,success=-1,count=-1,search_state=-1,target_count=-1;
    unsigned char state=255;uint64_t lobby=0;
    bool valid=read(p+0x18,done)&&read(p+0x1c,success)&&read(p+0x30,search)
        &&read(p+0x40,state)&&read(p+0x48,targets)&&read(p+0x50,target_count)
        &&target_count>=0&&target_count<=8&&search
        &&read(search+0x10,count)&&read(search+0x18,search_state);
    if(valid&&target_count==1)valid=targets&&read(targets,lobby);
    FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
    AcquireSRWLockExclusive(&lock);
    FILE* f=nullptr;if(!_wfopen_s(&f,log_path,L"ab")&&f){
        fprintf(f,"{\"evidence\":\"RUNTIME_INVITE_LOOKUP\",\"event\":\"%s\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"layout_valid\":%s,\"task_done\":%ld,\"task_success\":%ld,\"task_state\":%u,\"target_count\":%ld,\"target_lobby\":\"%llu\",\"search_state\":%ld,\"result_count\":%ld,\"multiplayer_pass\":false}\n",
          event,GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,
          valid?"true":"false",done,success,(unsigned)state,target_count,lobby,search_state,count);
        fclose(f);
    }ReleaseSRWLockExclusive(&lock);
}
static void lookup_finalize(void* self) {
    TraceCall lifetime(2);
    lookup_record("invite_lookup_finalize_before",self);
    lookup_finalize_original(self);
    // Finalize retains task-owned search. ReadProcessMemory fails closed if absent.
    lookup_record("invite_lookup_finalize_after",self);
}
static void lookup_delegates(void* self) {
    TraceCall lifetime(3);
    lookup_record("invite_lookup_delegates_before",self);
    lookup_delegates_original(self); // Unchanged arguments, exactly one call.
    record("invite_lookup_delegates_returned"); // Never retain/dereference self after callbacks.
}
static bool install_lookup_observer() {
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),a=0,b=0,t=0;
    if(!read(base+0x250b398,a)||a!=base+0x33b8c0||!read(base+0x250b3a0,b)||b!=base+0x35e2a0
        ||!read(base+0x250b3c0,t)||t!=base+0x357cc0)return false;
    lookup_finalize_original=(Method)a;lookup_delegates_original=(Method)b;
    if(!exchange((void**)(base+0x250b398),(void*)a,(void*)&lookup_finalize))return false;
    if(!exchange((void**)(base+0x250b3a0),(void*)b,(void*)&lookup_delegates)){
        exchange((void**)(base+0x250b398),(void*)&lookup_finalize,(void*)a);return false;
    }
    lookup_installed=true;record("invite_lookup_observer_installed");return true;
}
static void restore_lookup_observer() {
    if(!lookup_installed)return;
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr);
    bool a=exchange((void**)(base+0x250b398),(void*)&lookup_finalize,(void*)lookup_finalize_original);
    bool b=exchange((void**)(base+0x250b3a0),(void*)&lookup_delegates,(void*)lookup_delegates_original);
    record(a&&b?"invite_lookup_observer_restored":"invite_lookup_restore_failed");
    if(a&&b)lookup_installed=false;
}
