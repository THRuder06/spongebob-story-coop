// Exact-build native menu component lifecycle. No pause override, key synthesis,
// forced widget closure or input-priority edits. Included after input_probe.h.
#pragma once
struct MenuRoute { uintptr_t pc,menu; UiWeak pc_id,menu_id; };
static MenuRoute menu_route={};
static bool menu_thread() {
    return installed&&!finished&&deferred_thread
        &&GetCurrentThreadId()==(DWORD)InterlockedCompareExchange(&deferred_thread,0,0);
}
static bool menu_ids(uintptr_t pc,uintptr_t menu,UiWeak& p,UiWeak& m) {
    auto base=(uintptr_t)GetModuleHandleW(nullptr);uintptr_t vt=0,push=0,pop=0;
    unsigned pc_flags=0,menu_flags=0;
    return ui_weak_identity(base,pc,p)&&ui_weak_identity(base,menu,m)
        &&read(pc+8,pc_flags)&&read(menu+8,menu_flags)
        &&!(pc_flags&0x18000)&&!(menu_flags&0x18000) // RF_BeginDestroyed | RF_FinishDestroyed
        &&read(pc,vt)&&read(vt+0xbb0,push)&&push==base+0x1ad1170
        &&read(vt+0xbb8,pop)&&pop==base+0x1acfc50;
}
static bool same_weak(UiWeak a,UiWeak b){return a.index==b.index&&a.serial==b.serial;}
static bool menu_pop_owned() {
    if(!menu_route.pc)return true;
    UiWeak p={},m={};UiArray a={};unsigned matches=0;
    auto base=(uintptr_t)GetModuleHandleW(nullptr);
    // Re-resolve identity before touching a previously observed object. Destruction
    // or replacement ends our ownership; never call native methods on that object.
    if(!menu_ids(menu_route.pc,menu_route.menu,p,m)
        ||!same_weak(p,menu_route.pc_id)||!same_weak(m,menu_route.menu_id)){
        record("menu_route_owner_expired");menu_route={};return true;
    }
    if(!ui_stack_read(base,menu_route.pc,menu_route.menu,a,m,matches)||matches>1)return false;
    if(matches==1){
        using Pop=bool(*)(void*,void*); // AL result verified in RVA1ACFC50.
        bool removed=((Pop)(base+0x1acfc50))((void*)menu_route.pc,(void*)menu_route.menu);
        if(!removed||!ui_stack_read(base,menu_route.pc,menu_route.menu,a,m,matches)||matches)return false;
        record("menu_route_native_pop_verified");
    }else record("menu_route_already_removed_by_native");
    menu_route={};return true;
}
static bool menu_push_once(uintptr_t pc,uintptr_t menu) {
    if(menu_route.pc&&(menu_route.pc!=pc||menu_route.menu!=menu)&&!menu_pop_owned())return false;
    auto base=(uintptr_t)GetModuleHandleW(nullptr);UiArray a={};UiWeak p={},m={};unsigned matches=0;
    if(!menu_ids(pc,menu,p,m)||!ui_stack_read(base,pc,menu,a,m,matches)||matches>1)return false;
    if(menu_route.pc&&(!same_weak(p,menu_route.pc_id)||!same_weak(m,menu_route.menu_id)))return false;
    if(matches==1)return true; // Do not adopt or reorder an engine-owned registration.
    using Push=void(*)(void*,void*); // RCX PC, RDX component; verified native caller.
    ((Push)(base+0x1ad1170))((void*)pc,(void*)menu);
    // Native Push allocates the weak serial, maintains priority and the array.
    if(!ui_stack_read(base,pc,menu,a,m,matches)||matches!=1||m.serial<=0)return false;
    menu_route={pc,menu,p,m};record("menu_route_native_push_verified");return true;
}
static bool menu_request(uint64_t (&v)[3]) {
    wchar_t path[MAX_PATH];wcscpy_s(path,log_path);auto slash=wcsrchr(path,L'\\');if(!slash)return false;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"ui-input-sample.txt");
    FILE* f=nullptr;if(_wfopen_s(&f,path,L"rb")||!f)return false;
    char text[160]={};auto n=fread(text,1,sizeof(text)-1,f);bool large=!feof(f);fclose(f);
    return !large&&ui_request(text,n,v);
}
static void menu_cleanup() {
    if(!menu_route.pc)return;
    if(!menu_thread()){record("menu_route_cleanup_deferred_thread");return;}
    if(!menu_pop_owned()){record("menu_route_cleanup_failed");admission.invalid_request();}
}
extern "C" __declspec(dllexport) int observer_menu_push(void*) {
    if(!menu_thread()||admission.guard.phase!=m2b::Phase::Connected)return 0;
    uint64_t v[3]={};
    if(!menu_request(v)||!menu_push_once((uintptr_t)v[1],(uintptr_t)v[2])){
        record("menu_route_push_failed");admission.invalid_request();return 0;
    }
    return 1;
}
extern "C" __declspec(dllexport) int observer_menu_pop(void*) {
    if(!menu_thread())return 0;
    if(!menu_pop_owned()){record("menu_route_pop_failed");admission.invalid_request();return 0;}
    return 1;
}
extern "C" __declspec(dllexport) int observer_menu_selftest(void*) {
    // Isolated identity-mode native lifecycle test, never a fabricated remote join.
    if(!menu_thread()||released||admission.guard.phase!=m2b::Phase::Idle||menu_route.pc)return 0;
    wchar_t path[MAX_PATH];wcscpy_s(path,log_path);auto slash=wcsrchr(path,L'\\');if(!slash)return 0;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"menu-route-test.txt");
    if(GetFileAttributesW(path)==INVALID_FILE_ATTRIBUTES)return 0;
    uint64_t v[3]={};if(!menu_request(v))return 0;
    UiArray a={};UiWeak m={};unsigned count=0;auto base=(uintptr_t)GetModuleHandleW(nullptr);
    if(!ui_stack_read(base,(uintptr_t)v[1],(uintptr_t)v[2],a,m,count)||count)return 0;
    if(!menu_push_once((uintptr_t)v[1],(uintptr_t)v[2])
        ||!menu_push_once((uintptr_t)v[1],(uintptr_t)v[2])
        ||!menu_pop_owned()||!menu_pop_owned())return 0;
    if(!ui_stack_read(base,(uintptr_t)v[1],(uintptr_t)v[2],a,m,count)||count)return 0;
    record("menu_route_identity_selftest_pass");
    // Leave one verified registration for the real supervised cancellation path.
    // MainMenu only, no key injection; observer_cancel must remove this owned entry.
    if(!menu_push_once((uintptr_t)v[1],(uintptr_t)v[2]))return 0;
    record("menu_route_identity_cleanup_armed");return 1;
}
