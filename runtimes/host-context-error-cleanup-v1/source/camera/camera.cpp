// Pinned native-owner binding; preserves all original native calls exactly once.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>
#include "owner_policy.h"
using One=void(*)(void*);
using Two=void(*)(void*,void*);
static HMODULE module;
static uintptr_t base;
static One native_create,native_callback;
static Two native_initialize;
static void** slots[3];
static bool installed,finished;
static DWORD owner_thread;
static wchar_t log_path[MAX_PATH],stop_path[MAX_PATH];
static __declspec(thread) uintptr_t creating;
struct Entry {uintptr_t camera;int index;unsigned callbacks,initializers;};
static Entry entries[128];
static unsigned used;
static SRWLOCK log_lock=SRWLOCK_INIT;
template<class T> bool read(uintptr_t p,T& value){SIZE_T n=0;return ReadProcessMemory(GetCurrentProcess(),(void*)p,&value,sizeof(value),&n)&&n==sizeof(value);}
static uintptr_t ptr(uintptr_t p){uintptr_t v=0;read(p,v);return v;}
static bool pine_controller(uintptr_t p){
    uintptr_t expected=ptr(base+0x32cafd0),actual=ptr(p+0x10),array=0,match=0;
    int depth=-1,count=-1;
    return p&&expected&&actual&&read(expected+0x38,depth)&&depth>=0&&depth<128
        &&read(actual+0x38,count)&&count>=depth&&read(actual+0x30,array)
        &&read(array+8*depth,match)&&match==expected+0x30;
}
static Entry* entry(uintptr_t p){
    int index=-1;if(!read(p+0xc,index))return nullptr;
    for(unsigned i=0;i<used;++i)if(entries[i].camera==p&&entries[i].index==index)return entries+i;
    if(used==128)return nullptr;
    entries[used]={p,index,0,0};return entries+used++;
}
static void record(const char* event,uintptr_t camera=0,uintptr_t controller=0){
    AcquireSRWLockExclusive(&log_lock);
    FILE* f=nullptr;if(_wfopen_s(&f,log_path,L"ab")||!f){ReleaseSRWLockExclusive(&log_lock);return;}
    FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
    uintptr_t pc=camera?ptr(camera+0x240):0,actor_owner=camera?ptr(camera+0x108):0;
    Entry* e=camera?entry(camera):nullptr;
    fprintf(f,"{\"event\":\"%s\",\"utc_ms\":%llu,\"tick_ms\":%llu,\"thread\":%lu,\"camera\":\"%llx\",\"camera_class\":\"%llx\",\"pc_owner\":\"%llx\",\"actor_owner\":\"%llx\",\"controller\":\"%llx\",\"controller_class\":\"%llx\",\"creating\":\"%llx\",\"pc_is_pine\":%s,\"actor_owner_is_pine\":%s,\"controller_is_pine\":%s,\"callbacks\":%u,\"initializers\":%u}\n",
        event,(u.QuadPart-116444736000000000ULL)/10000,GetTickCount64(),GetCurrentThreadId(),camera,camera?ptr(camera+0x10):0,pc,actor_owner,controller,controller?ptr(controller+0x10):0,creating,
        pine_controller(pc)?"true":"false",pine_controller(actor_owner)?"true":"false",pine_controller(controller)?"true":"false",e?e->callbacks:0,e?e->initializers:0);
    fclose(f);ReleaseSRWLockExclusive(&log_lock);
}
static void create(void* self){
    if(GetCurrentThreadId()!=owner_thread)record("failed_native_creation_thread");
    uintptr_t prior=creating;creating=(uintptr_t)self;record("create_enter",0,creating);
    native_create(self);
    record("create_return",ptr((uintptr_t)self+0x2d8),(uintptr_t)self);creating=prior;
}
static void callback(void* self){
    if(GetCurrentThreadId()!=owner_thread)record("failed_native_callback_thread");
    auto p=(uintptr_t)self;auto e=entry(p);if(e)++e->callbacks;
    record("callback_enter",p,ptr(p+0x240));
    if(e&&may_bind_owner(creating,ptr(p+0x108),ptr(p+0x240),pine_controller(creating),
        creating&&ptr(p+0x10)==ptr(creating+0x2e0),GetCurrentThreadId()==owner_thread,e->callbacks,e->initializers)){
        // Actor::Owner is established by the original spawn, and is the receiver
        // whose original creation routine will call InitializeFor after returning.
        // Fill only the NULL PCOwner slot, with that SAME native identity. The
        // original callback/base lifecycle and later InitializeFor still run once.
        void* prior=InterlockedCompareExchangePointer((void**)(p+0x240),(void*)creating,nullptr);
        record(prior?"failed_owner_race":"native_owner_bound_before_callback",p,creating);
    }
    native_callback(self);
    record("callback_return",p,ptr(p+0x240));
}
static void initialize(void* self,void* controller){
    if(GetCurrentThreadId()!=owner_thread)record("failed_native_initializer_thread");
    auto p=(uintptr_t)self;auto e=entry(p);if(e)++e->initializers;
    record("initialize_enter",p,(uintptr_t)controller);
    native_initialize(self,controller);
    record("initialize_return",p,(uintptr_t)controller);
}
static bool exchange(void** slot,void* expected,void* desired){
    DWORD old=0;if(!VirtualProtect(slot,sizeof(void*),PAGE_READWRITE,&old))return false;
    void* prior=InterlockedCompareExchangePointer(slot,desired,expected);
    DWORD ignored=0;bool ok=VirtualProtect(slot,sizeof(void*),old,&ignored)!=0;
    return prior==expected&&ok;
}
static void* original(unsigned i){return i==0?(void*)native_create:i==1?(void*)native_callback:(void*)native_initialize;}
static void* replacement(unsigned i){return i==0?(void*)&create:i==1?(void*)&callback:(void*)&initialize;}
#include "writer_probe.h"
extern "C" __declspec(dllexport) int camera_tick(void*){
    if(finished)return 0;
    if(installed){
        // A maintenance dispatch can arrive from a non-game ProcessEvent thread.
        // Defer all slot mutation and object inspection; never adopt that thread.
        // A later owner-thread pulse performs restoration, or process exit clears it.
        if(GetCurrentThreadId()!=owner_thread){record("maintenance_deferred_thread");return 0;}
        writer_flush();
        if(GetFileAttributesW(stop_path)==INVALID_FILE_ATTRIBUTES)return 0;
        bool writer_ok=writer_restore();
        bool ok=true;for(int i=2;i>=0;--i)ok=exchange(slots[i],replacement(i),original(i))&&ok;
        record(ok&&writer_ok?"restored":"failed_restore");finished=true;return 0;
    }
    wchar_t path[MAX_PATH];DWORD n=GetModuleFileNameW(module,path,MAX_PATH);if(!n||n>=MAX_PATH)return 0;
    auto slash=wcsrchr(path,L'\\');if(!slash)return 0;slash[1]=0;
    swprintf_s(log_path,L"%scamera-lifecycle.jsonl",path);swprintf_s(stop_path,L"%scamera-stop.txt",path);
    base=(uintptr_t)GetModuleHandleW(nullptr);
    // Reflected layout receipts are pinned to the launcher-verified executable SHA.
    // Avoid repeating the problematic Lua reflection bootstrap. No DllMain hooks.
    slots[0]=(void**)(base+0x2631d50+0xc18);slots[1]=(void**)(base+0x268eea8+0x310);slots[2]=(void**)(base+0x268eea8+0x6a0);
    uintptr_t expected[]={base+0x1ad65d0,base+0x722450,base+0x1acbfc0};
    for(unsigned i=0;i<3;++i)if(ptr((uintptr_t)slots[i])!=expected[i]){record("failed_slot_pin");finished=true;return 0;}
    native_create=(One)expected[0];native_callback=(One)expected[1];native_initialize=(Two)expected[2];
    HMODULE pinned=nullptr;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN|GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,(LPCWSTR)&camera_tick,&pinned)){record("failed_module_pin");finished=true;return 0;}
    for(unsigned i=0;i<3;++i)if(!exchange(slots[i],original(i),replacement(i))){
        while(i>0){--i;exchange(slots[i],replacement(i),original(i));}
        record("failed_install");finished=true;return 0;
    }
    owner_thread=GetCurrentThreadId();installed=true;record("installed_native_owner_fix");
    if(!writer_install())record("failed_writer_start");
    return 0;
}
BOOL WINAPI DllMain(HINSTANCE h,DWORD reason,LPVOID){if(reason==DLL_PROCESS_ATTACH){module=h;DisableThreadLibraryCalls(h);}return TRUE;}

#include "input_probe.h"
extern "C" __declspec(dllexport) int observer_ui_input(void*) {
    if(!installed||finished||GetCurrentThreadId()!=owner_thread)return 0;
    return ui_input_sample(log_path)?1:0; // Echo sole literal true Lua argument.
}

extern "C" __declspec(dllexport) int observer_ui_gate(void*) {
    if(!installed||finished)return 0;
    if(GetCurrentThreadId()!=owner_thread){record("ui_probe_deferred_thread");return 0;}
    return 1;
}
