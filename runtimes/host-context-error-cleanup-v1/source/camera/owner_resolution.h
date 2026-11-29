// Only the pinned PitchCurves GetPlayerCharacter call is redirected.
// No global getter hook, UObject field write, modifier suppression or extra scheduler.
#pragma once
#include <string.h>
#include <limits.h>
using CharacterLookup=void*(*)(void*,int);
static CharacterLookup character_lookup;
struct RouteContext {
    uintptr_t modifier=0,world=0,pawn=0,index0=0,actual=0;
    unsigned calls=0;unsigned reason=0;bool valid=false;
};
static __declspec(thread) RouteContext* route_context;
static volatile LONG route_failure=0;
static bool route_installed=false;
static void* route_relay;
static uintptr_t route_site;
__declspec(align(16)) static unsigned char route_original[16],route_patch[16];
static void route_fail(LONG why){InterlockedCompareExchange(&route_failure,why,0);}
static bool route_is_a(uintptr_t object,uintptr_t expected){
    auto actual=ptr(object+0x10);int depth=-1,count=-1;uintptr_t array=0,found=0;
    return writer_live(object)&&writer_live(expected)&&writer_live(actual)
        &&read(expected+0x38,depth)&&depth>=0&&depth<128&&read(actual+0x38,count)&&count>=depth
        &&read(actual+0x30,array)&&read(array+8*depth,found)&&found==expected+0x30;
}
static uintptr_t route_world(uintptr_t actor){
    // Exact common Actor::GetWorld body, pinned against all three native default classes.
    if(!writer_live(actor)||!writer_live(ptr(actor+0x20))||ptr(ptr(actor)+0x150)!=base+0x164c7d0)return 0;
    return (uintptr_t)((void*(*)(void*))(base+0x164c7d0))((void*)actor);
}
static RouteContext route_prepare(uintptr_t modifier){
    RouteContext c;c.modifier=modifier;c.reason=1;
    if(GetCurrentThreadId()!=owner_thread||!writer_live(modifier)||ptr(modifier)!=base+0x26354f8)return c;
    c.reason=2;auto camera=ptr(modifier+0x30);
    if(!writer_live(camera)||ptr(camera)!=base+0x268eea8)return c;
    c.reason=3;auto pc=ptr(camera+0x240);
    if(!writer_live(pc)||!pine_controller(pc)||ptr(camera+0x108)!=pc||ptr(pc+0x2d8)!=camera)return c;
    c.reason=4;auto pawn=ptr(pc+0x270);
    // This is the same exact-build static class getter used by the original method.
    auto klass=(uintptr_t)((void*(*)())(base+0x7e0080))();
    if(!route_is_a(pawn,klass))return c;
    // Pawn.ActorOwner is not its possession controller in this game. Exact
    // registered Pawn.GetController thunk reads +0x278 (pin below).
    c.reason=5;if(ptr(pawn+0x278)!=pc)return c;
    c.reason=6;auto boom=ptr(pawn+0x670);
    if(!writer_boom(boom).valid)return c;
    c.reason=7;if(ptr(boom+0x20)!=pawn)return c;
    c.reason=8;auto world=route_world(camera);
    if(!writer_live(world)||route_world(pc)!=world||route_world(pawn)!=world)return c;
    c.world=world;c.pawn=pawn;
    c.reason=9;c.index0=(uintptr_t)character_lookup((void*)world,0);
    c.valid=writer_live(c.index0);if(c.valid)c.reason=0;
    return c;
}
struct RouteScope {
    RouteContext* previous;
    explicit RouteScope(RouteContext& c):previous(route_context){route_context=&c;}
    ~RouteScope(){route_context=previous;}
};
static void* route_character(void* world,int index){
    auto c=route_context;
    if(GetCurrentThreadId()!=owner_thread){route_fail(1);return character_lookup(world,index);}
    if(!c||!c->valid||index!=0||c->world!=(uintptr_t)world){route_fail(2);return character_lookup(world,index);}
    ++c->calls;
    if(c->calls!=1||!writer_live(c->pawn)){route_fail(3);return character_lookup(world,index);}
    // Local-owner path still executes the original lookup. Remote returns the real
    // verified character; native cast, base-length/curve/socket work continue unchanged.
    c->actual=c->pawn==c->index0?(uintptr_t)character_lookup(world,index):c->pawn;
    if(c->actual!=c->pawn){route_fail(4);return (void*)c->actual;}
    return (void*)c->actual;
}
static bool route_rel32(uintptr_t call,uintptr_t target,int32_t& value){
    auto delta=(int64_t)target-(int64_t)(call+5);
    if(delta<INT32_MIN||delta>INT32_MAX)return false;
    value=(int32_t)delta;return true;
}
static bool route_exchange(uintptr_t site,const unsigned char* expected,const unsigned char* desired){
    if(site&15)return false;
    __declspec(align(16)) LONG64 cmp[2],want[2];memcpy(cmp,expected,16);memcpy(want,desired,16);
    DWORD old=0;if(!VirtualProtect((void*)site,16,PAGE_EXECUTE_READWRITE,&old))return false;
    bool swapped=InterlockedCompareExchange128((volatile LONG64*)site,want[1],want[0],cmp)!=0;
    DWORD ignored=0;bool protected_ok=VirtualProtect((void*)site,16,old,&ignored)!=0;
    bool flushed=FlushInstructionCache(GetCurrentProcess(),(void*)site,16)!=0;
    return swapped&&protected_ok&&flushed;
}
static bool route_restore(){
    if(!route_installed)return true;
    // At the existing serial owner-thread boundary, before removing pitch wrapper.
    if(GetCurrentThreadId()!=owner_thread||route_context){route_fail(5);return false;}
    bool ok=route_exchange(route_site,route_patch,route_original);
    if(ok)route_installed=false;
    record(ok?"owner_resolution_restored":"failed_owner_resolution_restore");
    // The RX relay remains process-lifetime pinned; do not free a possibly in-flight target.
    return ok;
}
static bool route_install(){
    if(GetCurrentThreadId()!=owner_thread||route_context||!IsProcessorFeaturePresent(PF_COMPARE_EXCHANGE128))return false;
    static const unsigned char controller_pin[]={0x48,0x8b,0x81,0x78,0x02,0,0,0x49,0x89,0,0xc3};
    if(memcmp((void*)(base+0x1dac095),controller_pin,sizeof(controller_pin)))return false;
    route_site=base+0x737f10;
    // Whole aligned 16-byte window: last byte of preceding indirect call, setup,
    // original direct call, and following mov/test. Only call displacement changes.
    static const unsigned char expected[16]={0x00,0x48,0x8b,0xc8,0x33,0xd2,0xe8,0x35,0x7e,0x15,0x01,0x48,0x8b,0xf8,0x48,0x85};
    if(memcmp((void*)route_site,expected,16))return false;
    memcpy(route_original,expected,16);memcpy(route_patch,expected,16);
    character_lookup=(CharacterLookup)(base+0x188fd50);
    // Bounded near allocation; no overwrite of occupied game/image pages.
    SYSTEM_INFO si;GetSystemInfo(&si);uintptr_t gran=si.dwAllocationGranularity;
    for(uintptr_t d=gran;d<0x70000000&&!route_relay;d+=gran){
        for(int direction=1;direction>=-1;direction-=2){
            uintptr_t candidate=(uintptr_t)((int64_t)(route_site&~(gran-1))+direction*(int64_t)d);
            if(candidate<(uintptr_t)si.lpMinimumApplicationAddress||candidate>(uintptr_t)si.lpMaximumApplicationAddress)continue;
            route_relay=VirtualAlloc((void*)candidate,4096,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
            if(route_relay)break;
        }
    }
    if(!route_relay)return false;
    unsigned char code[14]={0xff,0x25,0,0,0,0};auto target=(uintptr_t)&route_character;memcpy(code+6,&target,8);memcpy(route_relay,code,14);
    DWORD old=0;int32_t disp=0;
    if(!route_rel32(base+0x737f16,(uintptr_t)route_relay,disp)
       ||!VirtualProtect(route_relay,4096,PAGE_EXECUTE_READ,&old)
       ||!FlushInstructionCache(GetCurrentProcess(),route_relay,14)){
        VirtualFree(route_relay,0,MEM_RELEASE);route_relay=nullptr;return false;
    }
    memcpy(route_patch+7,&disp,4);
    bool ok=route_exchange(route_site,route_original,route_patch);
    route_installed=memcmp((void*)route_site,route_patch,16)==0;
    if(!ok){if(route_installed)route_restore();return false;}
    record("owner_resolution_installed_single_call");return true;
}
