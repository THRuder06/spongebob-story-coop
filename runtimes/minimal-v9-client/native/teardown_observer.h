// Included after all wrapper definitions. No callback registration or task calls.
// Hook state comes from actual slots, not "installed=false" bookkeeping alone.
#pragma once
#include <share.h>
static int td_slot(uintptr_t address,uintptr_t original,uintptr_t ours) {
    uintptr_t value=0;if(!read(address,value))return 0;
    return value==original?1:value==ours?2:0;
}
static void teardown_snapshot(const char* event) {
    if(!log_path[0])return;
    uintptr_t b=(uintptr_t)GetModuleHandleW(nullptr);
    const uintptr_t slots[]={0x250b288,0x250b290,0x250b398,0x250b3a0,0x268a380,0x268a3b8,0x250b2b0,0x2509d70};
    const uintptr_t originals[]={0x33bd10,0x35ecf0,0x33b8c0,0x35e2a0,0x761520,0x39bae0,0x358470,0x35a830};
    const uintptr_t wrappers[]={(uintptr_t)&finalize,(uintptr_t)&delegates,(uintptr_t)&lookup_finalize,(uintptr_t)&lookup_delegates,
        (uintptr_t)&game_invite,(uintptr_t)&client_join,(uintptr_t)&join_tick,(uintptr_t)&watched_online_tick};
    int state[8];LONG entered[8],returned[8],active[8];
    for(unsigned i=0;i<8;++i){state[i]=td_slot(b+slots[i],b+originals[i],wrappers[i]);
        entered[i]=InterlockedCompareExchange(&td_entered[i],0,0);returned[i]=InterlockedCompareExchange(&td_returned[i],0,0);active[i]=InterlockedCompareExchange(&td_active[i],0,0);}
    wchar_t path[MAX_PATH];wcscpy_s(path,log_path);auto slash=wcsrchr(path,L'\\');if(!slash)return;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"teardown.jsonl");
    FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
    FILE* f=_wfsopen(path,L"ab",_SH_DENYNO);bool ok=false;
    if(f){int n=fprintf(f,"{\"schema\":\"native-lifetime-v1\",\"evidence\":\"RUNTIME_NATIVE_SLOT_OBSERVATION\",\"event\":\"%s\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"owner_thread\":%ld,\"released\":%s,\"phase\":%u,\"failure\":%u,\"slot_states\":[",
        event,GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,
        InterlockedCompareExchange(&deferred_thread,0,0),released?"true":"false",(unsigned)admission.guard.phase,(unsigned)admission.guard.failure);
        for(unsigned i=0;i<8;++i)n+=fprintf(f,"%s%d",i?",":"",state[i]);
        n+=fprintf(f,"],\"entered\":[");for(unsigned i=0;i<8;++i)n+=fprintf(f,"%s%ld",i?",":"",entered[i]);
        n+=fprintf(f,"],\"returned\":[");for(unsigned i=0;i<8;++i)n+=fprintf(f,"%s%ld",i?",":"",returned[i]);
        n+=fprintf(f,"],\"in_flight\":[");for(unsigned i=0;i<8;++i)n+=fprintf(f,"%s%ld",i?",":"",active[i]);
        n+=fprintf(f,"],\"join_delegate_forwarded\":%ld,\"join_delegate_denied\":%ld,\"actual_late_success_denied\":%ld,\"owned_menu_registration\":%s,\"mod_steam_callbacks\":0,\"mod_retained_result_objects\":0,\"engine_pending_tasks\":null,\"engine_delegates_remaining\":null,\"session_removed\":null,\"module_process_pinned\":true,\"scope\":\"owned_hooks_and_observed_calls_not_engine_task_destruction\"}\n",
          InterlockedCompareExchange(&td_forwarded,0,0),InterlockedCompareExchange(&td_denied,0,0),InterlockedCompareExchange(&td_late_success_denied,0,0),menu_route.pc?"true":"false");
        ok=n>=0&&ferror(f)==0;const int closed=fclose(f);ok=ok&&closed==0;
    }
    if(!ok){wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"teardown-io-error.txt");
        HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(h!=INVALID_HANDLE_VALUE){DWORD done=0;WriteFile(h,"TEARDOWN_IO_FAILED",18,&done,nullptr);CloseHandle(h);}}
}
