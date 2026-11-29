// Build-specific observation bridge. No UE SDK, Lua ABI structures, hooks,
// Steam initialization, callback pumping, JoinLobby, or native result fabrication.
// Lua calls this zero-result C function on its game thread via package.loadlib.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>
#include <time.h>
#include <share.h>
#include "../../native/teardown_policy.h"

static HMODULE module;
static unsigned long thread_id;
static uint64_t last_request;
static wchar_t request_path[MAX_PATH], response_path[MAX_PATH];
static bool initialized;
static volatile LONG listening,callback_hit,callback_success;
static uint64_t active_lobby,active_nonce,active_owner,active_user,deadline;
static int active_members;
static bool registered,queried;
static void* active_match;
static void* active_user_interface;
static uintptr_t verified_iface,verified_ps;
static bool host_callback_verified;
static volatile LONG td_delivered,td_accepted,td_rejected,td_active,td_registrations,td_unregistrations;
static void metadata_snapshot(const char* event);
#ifdef M2B_TEST_FAULTS
static bool drop_callback;
static volatile LONG delivered,accepted;
#endif
// ABI declaration from Valve's public steam_api_common.h: three virtual methods,
// flags byte and callback ID, no virtual destructor. Game callback 505 vtable
// RVA 0x250A7E8 slot +0x10 -> RVA 0x340930 returns 0x18 (24 bytes).
struct LobbyUpdate { uint64_t lobby,member; unsigned char success; };
static_assert(sizeof(LobbyUpdate)==24,"LobbyDataUpdate_t ABI");
class Callback {
public:
    virtual void Run(void* p) {
        InterlockedIncrement(&td_delivered);InterlockedIncrement(&td_active);
        auto d=(LobbyUpdate*)p;
        if(m2b::metadata_allowed(InterlockedCompareExchange(&listening,0,0)!=0,d!=nullptr,d?d->lobby:0,d?d->member:0,active_lobby)) {
#ifdef M2B_TEST_FAULTS
            InterlockedIncrement(&delivered);
            if(drop_callback){InterlockedDecrement(&td_active);return;}
#endif
            InterlockedExchange(&callback_success,d->success?1:0);
            InterlockedExchange(&callback_hit,1);
            InterlockedIncrement(&td_accepted);
#ifdef M2B_TEST_FAULTS
            InterlockedIncrement(&accepted);
#endif
        }else InterlockedIncrement(&td_rejected);
        InterlockedDecrement(&td_active);
    }
    virtual void Run(void* p,bool io,uint64_t) { if(!io)Run(p); }
    virtual int GetCallbackSizeBytes() {return sizeof(LobbyUpdate);}
    unsigned char flags=0;
    int callback_id=0;
};
static_assert(sizeof(Callback)==16,"CCallbackBase ABI");
static Callback callback;
static void unbind() {
    InterlockedExchange(&listening,0);
    if(registered) {
        auto fn=(void(*)(void*))GetProcAddress(GetModuleHandleW(L"steam_api64.dll"),"SteamAPI_UnregisterCallback");
        if(fn){fn(&callback);InterlockedIncrement(&td_unregistrations);}
        registered=false;
    }
    metadata_snapshot("unbind");
}

template<class T> static bool read(uintptr_t p,T& value) {
    SIZE_T got=0;
    return p>65536 && ReadProcessMemory(GetCurrentProcess(),(void*)p,&value,sizeof(value),&got) && got==sizeof(value);
}
static bool paths() {
    if(initialized)return true;
    wchar_t p[MAX_PATH];DWORD n=GetModuleFileNameW(module,p,MAX_PATH);
    if(!n || n>=MAX_PATH)return false;
    wchar_t* slash=wcsrchr(p,L'\\');if(!slash)return false;slash[1]=0;
    if(swprintf_s(request_path,L"%srequest.txt",p)<0 || swprintf_s(response_path,L"%sresponse.json",p)<0)return false;
    initialized=true;return true;
}
static void response(uint64_t request,const char* status,uint64_t lobby=0,uint64_t owner=0,uint64_t user=0,int members=0) {
    wchar_t temp[MAX_PATH];if(swprintf_s(temp,L"%s.tmp",response_path)<0)return;
    FILE* f=nullptr;if(_wfopen_s(&f,temp,L"wb") || !f)return;
    fprintf(f,"{\"evidence\":\"RUNTIME_STEAM_API\",\"pid\":%lu,\"request\":\"%llu\",\"status\":\"%s\",\"lobby_id\":\"%llu\",\"owner_id\":\"%llu\",\"local_user_id\":\"%llu\",\"members\":%d}\n",
        GetCurrentProcessId(),(unsigned long long)request,status,(unsigned long long)lobby,(unsigned long long)owner,(unsigned long long)user,members);
    fclose(f);MoveFileExW(temp,response_path,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
}

static void metadata_snapshot(const char* event) {
    if(!paths())return;
    wchar_t path[MAX_PATH];wcscpy_s(path,request_path);auto slash=wcsrchr(path,L'\\');if(!slash)return;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"metadata-lifetime.jsonl");
    FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
    FILE* f=_wfsopen(path,L"ab",_SH_DENYNO);bool ok=false;
    if(f){int n=fprintf(f,"{\"schema\":\"host-callback-lifetime-v1\",\"evidence\":\"RUNTIME_OWN_CALLBACK\",\"event\":\"%s\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"registered_bookkeeping\":%s,\"registered_abi_flag\":%s,\"listening\":%s,\"delivered\":%ld,\"accepted\":%ld,\"rejected\":%ld,\"in_flight\":%ld,\"register_calls\":%ld,\"unregister_calls\":%ld,\"callback_hit\":%s,\"engine_pending_tasks\":null,\"session_removed\":null,\"scope\":\"one_mod_owned_LobbyDataUpdate_callback_only\"}\n",
        event,GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,
        registered?"true":"false",(callback.flags&1)?"true":"false",listening?"true":"false",
        td_delivered,td_accepted,td_rejected,td_active,td_registrations,td_unregistrations,callback_hit?"true":"false");
        ok=n>=0&&ferror(f)==0;const int closed=fclose(f);ok=ok&&closed==0;}
    if(!ok){wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"metadata-lifetime-io-error.txt");
        HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
        if(h!=INVALID_HANDLE_VALUE){DWORD done=0;WriteFile(h,"METADATA_IO_FAILED",18,&done,nullptr);CloseHandle(h);}}
}

extern "C" __declspec(dllexport) int bridge_tick(void*) {
    if(!paths())return 0;
    if(!thread_id)thread_id=GetCurrentThreadId();
    if(thread_id!=GetCurrentThreadId())return 0;
    if(registered) {
        if(InterlockedCompareExchange(&callback_hit,0,0)) {
            unbind();
            HMODULE s=GetModuleHandleW(L"steam_api64.dll");
            auto get_owner=(uint64_t(*)(void*,uint64_t))GetProcAddress(s,"SteamAPI_ISteamMatchmaking_GetLobbyOwner");
            auto get_user=(uint64_t(*)(void*))GetProcAddress(s,"SteamAPI_ISteamUser_GetSteamID");
            bool same=get_owner && get_user && get_owner(active_match,active_lobby)==active_owner && get_user(active_user_interface)==active_user;
            host_callback_verified=callback_success && same;
            response(active_nonce,callback_success && same?"own_host_verified_callback":"lobby_data_failed",active_lobby,active_owner,active_user,active_members);
        } else if((uint64_t)time(nullptr)>=deadline) {
            unbind();response(active_nonce,"callback_timeout",active_lobby);
        }
        return 0;
    }
    FILE* f=nullptr;if(_wfopen_s(&f,request_path,L"rb") || !f)return 0;
    uint64_t nonce=0,pid=0,expires=0,lobby=0,expected=0,iface=0,ps=0;char extra=0;
    int count=fscanf_s(f,"%llu %llu %llu %llu %llu %llu %llu %c",&nonce,&pid,&expires,&lobby,&expected,&iface,&ps,&extra,1u);fclose(f);
    if(count!=7 || !nonce || nonce<=last_request)return 0;
    last_request=nonce;
    uint64_t now=(uint64_t)time(nullptr);
    if(pid!=GetCurrentProcessId() || expires<=now || expires>now+60 || !lobby || !expected) {response(nonce,"invalid_request");return 0;}
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),vt=0,sub=0,back=0,arr=0;
    // Immutable game layout pins. Full executable hash is checked by the launcher.
    uintptr_t context_initializer=0;unsigned char code[5]={};SIZE_T got=0;
    const unsigned char expected_code[]={0x40,0x53,0x48,0x83,0xec};
    if(!read(base+0x30410f0,context_initializer) || context_initializer!=base+0x356090 ||
       !ReadProcessMemory(GetCurrentProcess(),(void*)(base+0x356090),code,5,&got) || got!=5 || memcmp(code,expected_code,5)) {
        response(nonce,"build_guard_failed");return 0;
    }
    int num=0;uintptr_t owner_ptr=0,info=0,player_ptr=0;uint64_t named_owner=0,native_lobby=0,player_id=0;
    if(!read((uintptr_t)iface,vt) || vt!=base+0x250ada8 || !read(iface+0x1a0,sub) || !read(sub+0xe0,back) || back!=iface ||
       !read(iface+0x1d8,arr) || !read(iface+0x1e0,num) || num!=1 || !read(arr+8,owner_ptr) ||
       !read(arr+0x98,info) || !read(owner_ptr+0x18,named_owner) || !read(info+0x48,native_lobby) ||
       !read(ps+664+8,player_ptr) || !read(player_ptr+0x18,player_id) || native_lobby!=lobby || named_owner!=expected || player_id!=expected) {
        response(nonce,"native_session_mismatch");return 0;
    }
    uintptr_t user_ptr=0,match_ptr=0;
    // Existing CSteamAPIContext: ContextInitData +0x10, user +8, matchmaking +0x20.
    if(!read(base+0x30410f0+0x18,user_ptr) || !read(base+0x30410f0+0x30,match_ptr) || !user_ptr || !match_ptr) {
        response(nonce,"steam_context_unavailable");return 0;
    }
    HMODULE steam=GetModuleHandleW(L"steam_api64.dll");if(!steam){response(nonce,"steam_module_missing");return 0;}
    auto get_owner=(uint64_t(*)(void*,uint64_t))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_GetLobbyOwner");
    auto get_user=(uint64_t(*)(void*))GetProcAddress(steam,"SteamAPI_ISteamUser_GetSteamID");
    auto get_members=(int(*)(void*,uint64_t))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_GetNumLobbyMembers");
    if(!get_owner || !get_user || !get_members){response(nonce,"exports_missing");return 0;}
    uint64_t owner=get_owner((void*)match_ptr,lobby),user=get_user((void*)user_ptr);
    int members=get_members((void*)match_ptr,lobby);
    if(owner!=expected || user!=expected || members!=1) {response(nonce,"steam_identity_mismatch",lobby,owner,user,members);return 0;}
    if(queried) {response(nonce,"one_query_per_process_limit");return 0;}
    auto reg=(void(*)(void*,int))GetProcAddress(steam,"SteamAPI_RegisterCallback");
    auto unreg=GetProcAddress(steam,"SteamAPI_UnregisterCallback");
    auto request_data=(bool(*)(void*,uint64_t))GetProcAddress(steam,"SteamAPI_ISteamMatchmaking_RequestLobbyData");
    if(!reg || !unreg || !request_data) {response(nonce,"callback_exports_missing");return 0;}
    // Keep our callback code alive until process exit even if Lua unloads its module.
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_PIN,(LPCWSTR)&bridge_tick,&pinned)) {
        response(nonce,"module_pin_failed");return 0;
    }
    queried=true;active_lobby=lobby;active_nonce=nonce;active_owner=owner;active_user=user;active_members=members;
    verified_iface=(uintptr_t)iface;verified_ps=(uintptr_t)ps;
    active_match=(void*)match_ptr;active_user_interface=(void*)user_ptr;
    deadline=now+10;InterlockedExchange(&callback_hit,0);InterlockedExchange(&callback_success,0);
    InterlockedExchange(&listening,1);reg(&callback,505);registered=true;InterlockedIncrement(&td_registrations);metadata_snapshot("registered");
    if(!request_data((void*)match_ptr,lobby)) {unbind();response(nonce,"request_data_rejected");return 0;}
    response(nonce,"awaiting_callback",lobby,owner,user,members);
    return 0;
}
extern "C" __declspec(dllexport) int bridge_cancel(void*) {
    unbind();
    if(paths()) {
        DeleteFileW(request_path);DeleteFileW(response_path);
        wchar_t temp[MAX_PATH];if(swprintf_s(temp,L"%s.tmp",response_path)>0)DeleteFileW(temp);
    }
    return 0;
}
#include "live_host.h"
#ifdef M2B_TEST_FAULTS
// Test DLL only. These exports do not exist in the production build.
extern "C" __declspec(dllexport) int bridge_test_drop(void*) {drop_callback=true;return 0;}
extern "C" __declspec(dllexport) int bridge_test_late(void*) {
    if(!registered && queried) {LobbyUpdate d={active_lobby,active_lobby,1};callback.Run(&d);}
    return 0;
}
extern "C" __declspec(dllexport) int bridge_test_status(void*) {
    if(!paths())return 0;
    wchar_t p[MAX_PATH];wcscpy_s(p,request_path);*wcsrchr(p,L'\\')=0;wcscat_s(p,L"\\test-state.txt");
    FILE* f=nullptr;if(!_wfopen_s(&f,p,L"wb") && f) {
        fprintf(f,"%d %d %ld %ld %ld %ld\n",registered?1:0,(callback.flags&1)?1:0,
                listening,callback_hit,delivered,accepted);fclose(f);
    }
    return 0;
}
#endif
BOOL WINAPI DllMain(HINSTANCE h,DWORD reason,LPVOID) {
    if(reason==DLL_PROCESS_ATTACH){module=h;DisableThreadLibraryCalls(h);}return TRUE;
}
