// Exact-build task completion observer. Does not call JoinLobby/GetAPICallResult.
// No task pointer is retained after the engine's virtual call returns.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>
static HMODULE module;
using Method=void(*)(void*);
static Method original_finalize,original_delegates;
static void** finalize_slot;static void** delegates_slot;
static bool installed,finished;
static bool deferred_enabled;
static volatile LONG observing;
static SRWLOCK lock=SRWLOCK_INIT;
static wchar_t log_path[MAX_PATH];
template<class T> static bool read(uintptr_t p,T& out){SIZE_T n=0;return ReadProcessMemory(GetCurrentProcess(),(void*)p,&out,sizeof(out),&n)&&n==sizeof(out);}
#include "admission_binding.h"
static AdmissionBinding admission;
#include "teardown_counts.h"
static void record(const char* event,void* task=nullptr){
    // Finalize is reached after the worker completed its own GetAPICallResult.
    // 0x18/0x1c completion/success; +0x50 requested lobby; +0x58 payload24.
    uint64_t requested=0,result=0,call=0;unsigned response=0;LONG done=0,success=0;
    if(task){auto p=(uintptr_t)task;read(p+0x18,done);read(p+0x1c,success);
        read(p+0x20,call);read(p+0x50,requested);read(p+0x58,result);read(p+0x68,response);}
    AcquireSRWLockExclusive(&lock);
    FILE* f=nullptr;if(!_wfopen_s(&f,log_path,L"ab")&&f){
        FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
        fprintf(f,"{\"evidence\":\"RUNTIME_TASK_OBSERVER\",\"event\":\"%s\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"requested_lobby\":\"%llu\",\"result_lobby\":\"%llu\",\"api_call\":\"%llu\",\"done\":%ld,\"success\":%ld,\"response\":%u,\"multiplayer_pass\":false}\n",
          event,GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,requested,result,call,done,success,response);
        fclose(f);
    }ReleaseSRWLockExclusive(&lock);
}
static void finalize(void* self){
    TraceCall lifetime(0);
    if(InterlockedCompareExchange(&observing,0,0))record("join_finalize_before",self);
    if(InterlockedCompareExchange(&observing,0,0))admission.completed(self);
    original_finalize(self); // Original executes exactly once, with unchanged this.
    if(InterlockedCompareExchange(&observing,0,0))record("join_finalize_after");
}
static void delegates(void* self){
    TraceCall lifetime(1);
    if(InterlockedCompareExchange(&observing,0,0))record("join_delegates_before",self);
    // Denied client admission cannot enter the game's success/ClientTravel path.
    // Do not invent a failure result; let the supervisor close the owned process.
    if(!m2b::delegate_allowed(deferred_enabled,admission.guard.phase)){
        InterlockedIncrement(&td_denied);
        LONG done=0,success=0;unsigned response=0;
        if(read((uintptr_t)self+0x18,done)&&read((uintptr_t)self+0x1c,success)&&read((uintptr_t)self+0x68,response)
            &&done==1&&success==1&&response==1
            &&(admission.guard.phase==m2b::Phase::Closing||admission.guard.phase==m2b::Phase::Closed||admission.guard.phase==m2b::Phase::Blocked))InterlockedIncrement(&td_late_success_denied);
        record("join_delegates_denied");teardown_snapshot("real_delegate_denied");return;
    }
    InterlockedIncrement(&td_forwarded);original_delegates(self);
    // Do not touch self after delegates: external handlers might change lifetime.
}
static bool exchange(void** slot,void* expected,void* replacement){
    DWORD old=0;if(!VirtualProtect(slot,sizeof(void*),PAGE_READWRITE,&old))return false;
    void* previous=InterlockedCompareExchangePointer(slot,replacement,expected);
    DWORD ignored=0;bool restored=VirtualProtect(slot,sizeof(void*),old,&ignored)!=0;
    return previous==expected && restored;
}
#include "invite_lookup_observer.h"
#include "game_route_observer.h"
#include "deferred_startup.h"
#include "startup_watch.h"
#include "world_binding.h"
// Lua calls this C function with exactly one literal true argument. Lua's C ABI
// returns the last N existing stack values: returning 1 echoes that argument;
// returning 0 produces nil. No Lua runtime imports or UObject access are needed.
// Only the pinned native subsystem Tick establishes thread ownership. A queue
// delivery to any other ProcessEvent thread is deferred BEFORE Lua object reads.
extern "C" __declspec(dllexport) int observer_dispatch_gate(void*) {
    if(!installed||finished||!deferred_enabled)return 0;
    const DWORD owner=(DWORD)InterlockedCompareExchange(&deferred_thread,0,0);
    if(!owner)return 0;
    if(GetCurrentThreadId()!=owner){record("lua_dispatch_deferred_wrong_thread");return 0;}
    if(!dispatch_health.accept(GetTickCount64()))return 0;
    return 1;
}
extern "C" __declspec(dllexport) int observer_identity(void*) {
    if(!installed||finished||!deferred_thread||GetCurrentThreadId()!=(DWORD)InterlockedCompareExchange(&deferred_thread,0,0))return 0;
    if(admission.guard.phase!=m2b::Phase::Idle||admission.guard.user)return 0;
    void* user=nullptr;void* match=nullptr;
    if(!admission.interfaces(user,match))return 0;
    auto fn=(uint64_t(*)(void*))GetProcAddress(GetModuleHandleW(L"steam_api64.dll"),"SteamAPI_ISteamUser_GetSteamID");
    if(fn){admission.guard.user=fn(user);admission.write_status();}
    return 0;
}
extern "C" __declspec(dllexport) int observer_tick(void*){
    if(finished)return 0;
    if(installed){admission.tick();return 0;}
    if(!log_path[0]){wchar_t p[MAX_PATH];DWORD n=GetModuleFileNameW(module,p,MAX_PATH);if(!n||n>=MAX_PATH)return 0;
        auto slash=wcsrchr(p,L'\\');if(!slash)return 0;slash[1]=0;swprintf_s(log_path,L"%sresult-observer.jsonl",p);}
    auto base=(uintptr_t)GetModuleHandleW(nullptr);uintptr_t a=0,b=0,t=0;
    // FOnlineAsyncTaskSteamJoinLobby vtable +0x10 Finalize, +0x18 TriggerDelegates.
    // Source pin is enforced by run_probe. These independent immutable pins reject
    // an unexpected table or an existing patch before any mutation.
    if(!read(base+0x250b288,a)||!read(base+0x250b290,b)||!read(base+0x250b2b0,t)
      ||a!=base+0x33bd10||b!=base+0x35ecf0||t!=base+0x358470){record("build_or_hook_guard_failed");finished=true;return 0;}
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN|GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,(LPCWSTR)&observer_tick,&pinned)){record("pin_failed");finished=true;return 0;}
    original_finalize=(Method)a;original_delegates=(Method)b;
    finalize_slot=(void**)(base+0x250b288);delegates_slot=(void**)(base+0x250b290);
    if(!exchange(finalize_slot,(void*)a,(void*)&finalize)){record("finalize_install_failed");finished=true;return 0;}
    if(!exchange(delegates_slot,(void*)b,(void*)&delegates)){
        exchange(finalize_slot,(void*)&finalize,(void*)a);record("delegate_install_failed");finished=true;return 0;}
    admission.init(module);installed=true;InterlockedExchange(&observing,1);record("installed_observation_only");return 0;
}
static void menu_cleanup();
extern "C" __declspec(dllexport) int observer_cancel(void*){
    menu_cleanup();
    cancel_startup_watch();
    restore_lookup_observer();
    restore_game_route();
    if(deferred_enabled&&released){
        // Keep completion denial installed until process exit. Restoring it now
        // would let a late native success enter ClientTravel during shutdown.
        finished=true;admission.cancel();record("client_draining_until_exit");teardown_snapshot("cancel_draining");return 0;
    }
    InterlockedExchange(&observing,0);finished=true;admission.cancel();
    if(installed){bool a=exchange(finalize_slot,(void*)&finalize,(void*)original_finalize);
        bool b=exchange(delegates_slot,(void*)&delegates,(void*)original_delegates);
        record(a&&b?"restored_both_slots":"restore_failed");installed=false;}
    teardown_snapshot("cancel_restored");return 0;
}
// Called synchronously at Lua entry, before scheduling the game-thread loop.
// A null context is a conservative precondition, not a positive lobby test.
extern "C" __declspec(dllexport) int observer_bootstrap(void*) {
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),user=0,match=0;
    bool ok=read(base+0x3041108,user)&&read(base+0x3041120,match);
    observer_tick(nullptr);
    if(!installed)return 0;
    // Reject an initialization race as well as an already initialized context.
    uintptr_t user_after=0,match_after=0;
    ok=ok&&read(base+0x3041108,user_after)&&read(base+0x3041120,match_after);
    user|=user_after;match|=match_after;
    record(ok&&!user&&!match?"boot_pre_steam_context":"boot_context_already_ready");
    if(!ok||user||match)observer_cancel(nullptr);
    return 0;
}
// Diagnostic only: fixed +connect_lobby 0 runner. This is not early-arm proof.
extern "C" __declspec(dllexport) int observer_watch_startup(void*) {
    observer_tick(nullptr);
    if(installed&&!install_startup_watch()){
        record("startup_watch_install_failed");observer_cancel(nullptr);
    }
    return 0;
}
extern "C" __declspec(dllexport) int observer_start_client(void*) {
    // A nonzero startup target would race Lua initialization. Never accept one.
    const wchar_t* command=GetCommandLineW();
    const wchar_t* option=wcsstr(command,L"+connect_lobby ");
    observer_tick(nullptr);
    if(!installed)return 0;
    if(!option||wcscmp(option,L"+connect_lobby 0")!=0){
        record("client_startup_arguments_rejected");admission.invalid_request();observer_cancel(nullptr);return 0;
    }
    deferred_enabled=true;
    if(!install_startup_watch()){
        record("startup_watch_install_failed");admission.invalid_request();observer_cancel(nullptr);return 0;
    }
    if(!install_lookup_observer()){
        record("invite_lookup_install_failed");admission.invalid_request();observer_cancel(nullptr);return 0;
    }
    if(!install_game_route()){
        record("game_route_install_failed");admission.invalid_request();observer_cancel(nullptr);return 0;
    }
    record("deferred_client_armed_no_invite");teardown_snapshot("armed");return 0;
}
extern "C" __declspec(dllexport) int observer_client_pulse(void*) {
    // Client admission advances only on the native subsystem Tick.
    // Lua's game-thread pulse only requests teardown.
    if(admission.guard.phase==m2b::Phase::Closing||admission.guard.phase==m2b::Phase::Blocked)
        observer_cancel(nullptr);
    return 0;
}
BOOL WINAPI DllMain(HINSTANCE h,DWORD why,LPVOID){if(why==DLL_PROCESS_ATTACH){module=h;DisableThreadLibraryCalls(h);}return TRUE;}

#include "input_probe.h"
extern "C" __declspec(dllexport) int observer_ui_input(void*) {
    if(!installed||finished||!deferred_thread||GetCurrentThreadId()!=(DWORD)InterlockedCompareExchange(&deferred_thread,0,0)){
        ui_fail(log_path,!installed?"not_installed":finished?"finished":!deferred_thread?"owner_thread_missing":"wrong_thread","observer_ui_input gate",{0,0,0});return 0;
    }
    return ui_input_sample(log_path)?1:0; // Echo sole literal true Lua argument.
}

#include "menu_route.h"

extern "C" __declspec(dllexport) int observer_ui_gate(void*) { return menu_thread()?1:0; }

#include "teardown_observer.h"
