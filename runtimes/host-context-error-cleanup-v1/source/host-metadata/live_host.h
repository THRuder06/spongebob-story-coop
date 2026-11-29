// Fresh read-only Steam/session snapshot. No lobby creation, join, callbacks or pumping.
// Called only inside the existing serial owner-thread endpoint action.
static uint64_t live_sequence;
extern "C" __declspec(dllexport) int bridge_live_host(void*) {
    if(!paths() || GetCurrentThreadId()!=thread_id || !host_callback_verified)return 0;
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),vt=0,sub=0,back=0,arr=0;
    uintptr_t op=0,ip=0,pp=0;int num=0,cap=0;
    uint64_t no=0,nl=0,pu=0;
    bool named=read(verified_iface,vt)&&vt==base+0x250ada8
        &&read(verified_iface+0x1a0,sub)&&read(sub+0xe0,back)&&back==verified_iface
        &&read(verified_iface+0x1d8,arr)&&read(verified_iface+0x1e0,num)&&read(verified_iface+0x1e4,cap)
        &&num==1&&cap>=num&&cap<=8&&read(arr+8,op)&&read(arr+0x98,ip)
        &&read(op,vt)&&vt==base+0x250a120&&read(ip,vt)&&vt==base+0x250a1d0
        &&read(op+0x18,no)&&read(ip+0x48,nl)&&read(verified_ps+672,pp)
        &&read(pp,vt)&&vt==base+0x250a120&&read(pp+0x18,pu)
        &&no==active_owner&&nl==active_lobby&&pu==active_user;
    HMODULE steam=GetModuleHandleW(L"steam_api64.dll");
    auto owner=(uint64_t(*)(void*,uint64_t))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_GetLobbyOwner");
    auto user=(uint64_t(*)(void*))GetProcAddress(steam,"SteamAPI_ISteamUser_GetSteamID");
    auto count=(int(*)(void*,uint64_t))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_GetNumLobbyMembers");
    auto member=(uint64_t(*)(void*,uint64_t,int))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex");
    uintptr_t ui=0,mi=0;
    bool context=read(base+0x3041108,ui)&&read(base+0x3041120,mi)
        &&ui==(uintptr_t)active_user_interface&&mi==(uintptr_t)active_match;
    bool valid=named&&context&&owner&&user&&count&&member;
    uint64_t actual_owner=0,actual_user=0,ids[2]={};int n=0;
    if(valid){
        actual_owner=owner((void*)mi,active_lobby);actual_user=user((void*)ui);
        n=count((void*)mi,active_lobby);valid=n>=1&&n<=2;
        if(valid)for(int i=0;i<n;++i)ids[i]=member((void*)mi,active_lobby,i);
        valid=valid&&actual_owner==active_owner&&actual_user==active_user&&count((void*)mi,active_lobby)==n;
    }
    FILETIME ft;GetSystemTimeAsFileTime(&ft);ULARGE_INTEGER u;u.LowPart=ft.dwLowDateTime;u.HighPart=ft.dwHighDateTime;
    LARGE_INTEGER q;QueryPerformanceCounter(&q);
    wchar_t path[MAX_PATH],tmp[MAX_PATH];wcscpy_s(path,response_path);auto slash=wcsrchr(path,L'\\');if(!slash)return 0;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"host-live.json");swprintf_s(tmp,L"%s.tmp",path);
    FILE* f=nullptr;if(_wfopen_s(&f,tmp,L"wb")||!f)return 0;
    int wrote=fprintf(f,"{\"evidence\":\"RUNTIME_STEAM_LIVE_HOST\",\"pid\":%lu,\"sequence\":%llu,\"utc_ms\":%llu,\"qpc\":%llu,\"initial_callback_verified\":true,\"valid\":%s,\"named_sessions\":%d,\"lobby_id\":\"%llu\",\"owner_id\":\"%llu\",\"local_user_id\":\"%llu\",\"members\":%d,\"member_ids\":[\"%llu\"%s",
       GetCurrentProcessId(),++live_sequence,(u.QuadPart-116444736000000000ULL)/10000,(uint64_t)q.QuadPart,
       valid?"true":"false",num,active_lobby,actual_owner,actual_user,n,ids[0],n==2?",":"");
    if(n==2)wrote+=fprintf(f,"\"%llu\"",ids[1]);
    wrote+=fprintf(f,"],\"metadata_callback_registered\":%s,\"metadata_callback_listening\":%s}\n",registered?"true":"false",listening?"true":"false");
    int closed=fclose(f);if(wrote>0&&!closed)MoveFileExW(tmp,path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
    return 0;
}
