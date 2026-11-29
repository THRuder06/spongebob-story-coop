// Pinned class-slot observation only. Never writes game object fields.
// ABI proven by rotation caller 1AD0C8D and arm caller 745E46.
#pragma once
static constexpr bool writer_capture=false; // Core profile: no development rows.
#include <math.h>
#include <intrin.h>
struct Rotation { float pitch,yaw,roll; };
using PitchCall=bool(*)(void*,void*,float,Rotation*,Rotation*);
using ArmCall=void(*)(void*,bool,bool,bool,float);
static PitchCall pitch_original;
static ArmCall arm_original;
static void** writer_slots[2];
static bool writer_installed=false;
static unsigned writer_slot_count=0;
static volatile LONG writer_wrong_thread=0;
static uint64_t writer_sequence=0,writer_calls=0,writer_total=0;
static unsigned writer_count=0;
static bool writer_overflow=false,writer_io_failed=false;
static wchar_t writer_path[MAX_PATH];
struct BoomState {uintptr_t object=0; float additive=0,arm=0,base_arm=0,socket=0,socket_out=0,socket_base=0; bool valid=false,consume_enabled=false;};
struct WriterRow {
    uint64_t seq=0,call=0,qpc=0;
    uintptr_t object=0,owner=0,pc=0,owner_pawn=0,destination_pawn=0,target=0,caller=0;
    BoomState destination,owned,index0_boom;
    uintptr_t index0_pawn=0,resolved_pawn=0;unsigned resolver_calls=0;
    float cached=0,dt=0,pitch=0,delta=0;
    unsigned kind=0,phase=0,disabled=0;
    DWORD thread=0;
    bool valid=false,result=false;
};
static WriterRow writer_rows[8192];
static bool writer_live(uintptr_t p) {
    int index=-1,total=0; uintptr_t chunks=0,chunk=0,item=0,actual=0;unsigned flags=0;
    if(!p||!read(p+0xc,index)||index<0||!read(base+0x331f7a8+0x24,total)||index>=total
       ||total>16000000||!read(base+0x331f7a8+0x10,chunks)||!chunks
       ||!read(chunks+8*(index/65536),chunk)||!chunk)return false;
    item=chunk+24*(index%65536);
    return read(item,actual)&&actual==p&&read(item+8,flags)&&!(flags&0x30000000);
}
static BoomState writer_boom(uintptr_t p) {
    BoomState s;s.object=p;unsigned char flags=0;
    s.valid=writer_live(p)&&ptr(p)==base+0x26317e0&&read(p+0x2a0,s.additive)
        &&read(p+0x2b8,s.socket)&&read(p+0x224,s.socket_out)&&read(p+0x2d4,s.socket_base)
        &&read(p+0x218,s.arm)&&read(p+0x2bc,s.base_arm)&&read(p+0xaf,flags)
        &&isfinite(s.socket)&&isfinite(s.socket_out)&&isfinite(s.socket_base)&&isfinite(s.additive)&&isfinite(s.arm)&&isfinite(s.base_arm);
    s.consume_enabled=(flags&2)!=0;return s;
}
#include "owner_resolution.h"
static WriterRow writer_snapshot(unsigned kind,void* self,void* target,float dt,Rotation* rotation,Rotation* delta,uintptr_t caller) {
    WriterRow r;r.kind=kind;r.object=(uintptr_t)self;r.target=(uintptr_t)target;
    r.thread=GetCurrentThreadId();r.dt=dt;r.caller=caller>=base?caller-base:0;
    if(!writer_live(r.object))return r;
    if(kind==1){
        if(ptr(r.object)!=base+0x26354f8)return r;
        r.owner=ptr(r.object+0x30);
        if(!writer_live(r.owner)||ptr(r.owner)!=base+0x268eea8)return r;
        r.pc=ptr(r.owner+0x240);
        if(!writer_live(r.pc)||!pine_controller(r.pc))return r;
        r.owner_pawn=ptr(r.pc+0x270);
        if(writer_live(r.owner_pawn))r.owned=writer_boom(ptr(r.owner_pawn+0x670));
        // Pre-state is the validated intended owner. Post-state is attributed only
        // after the actual in-method resolver returned this exact native Pawn.
        auto ctx=route_context;
        if(!ctx||!ctx->valid||ctx->modifier!=r.object)return r;
        r.destination_pawn=ctx->actual?ctx->actual:ctx->pawn;
        r.index0_pawn=ctx->index0;r.resolved_pawn=ctx->actual;r.resolver_calls=ctx->calls;
        if(writer_live(r.destination_pawn))r.destination=writer_boom(ptr(r.destination_pawn+0x670));
        if(writer_live(r.index0_pawn))r.index0_boom=writer_boom(ptr(r.index0_pawn+0x670));
        unsigned bits=0;Rotation rot={},del={};
        if(!read(r.object+0x28,bits)||!read(r.object+0x60,r.cached)
           ||!read((uintptr_t)rotation,rot)||!read((uintptr_t)delta,del))return r;
        r.disabled=(bits>>2)&1;r.pitch=rot.pitch;r.delta=del.pitch;
        r.valid=r.destination.valid&&isfinite(r.cached)&&isfinite(r.pitch)&&isfinite(r.delta);
    }else{
        r.destination=writer_boom(r.object);r.valid=r.destination.valid;
    }
    return r;
}
static void writer_enqueue(WriterRow r,uint64_t call,unsigned phase,bool result) {
    // Bound both memory and total file size. A full buffer is a failed diagnostic,
    // never permission to drop samples silently or interfere with native execution.
    if(writer_count==8192||writer_total>=2000000){writer_overflow=true;return;}
    LARGE_INTEGER q;QueryPerformanceCounter(&q);
    r.seq=++writer_sequence;r.call=call;r.phase=phase;r.result=result;r.qpc=q.QuadPart;
    writer_rows[writer_count++]=r;++writer_total;
}
static bool writer_pitch(void* self,void* target,float dt,Rotation* rotation,Rotation* delta) {
    if(GetCurrentThreadId()!=owner_thread){InterlockedExchange(&writer_wrong_thread,1);return pitch_original(self,target,dt,rotation,delta);}
    auto caller=(uintptr_t)_ReturnAddress();auto call=++writer_calls;
    auto ctx=route_prepare((uintptr_t)self);RouteScope scope(ctx);
    if(!ctx.valid)route_fail(100+(LONG)ctx.reason);
    if(writer_capture)writer_enqueue(writer_snapshot(1,self,target,dt,rotation,delta,caller),call,0,false);
    bool result=pitch_original(self,target,dt,rotation,delta);
    if(ctx.calls!=1||ctx.actual!=ctx.pawn)route_fail(7);
    if(writer_capture)writer_enqueue(writer_snapshot(1,self,target,dt,rotation,delta,caller),call,1,result);
    return result;
}
static void writer_arm(void* self,bool trace,bool location_lag,bool rotation_lag,float dt) {
    if(GetCurrentThreadId()!=owner_thread){InterlockedExchange(&writer_wrong_thread,1);arm_original(self,trace,location_lag,rotation_lag,dt);return;}
    auto caller=(uintptr_t)_ReturnAddress();auto call=++writer_calls;
    if(writer_capture)writer_enqueue(writer_snapshot(2,self,nullptr,dt,nullptr,nullptr,caller),call,0,false);
    arm_original(self,trace,location_lag,rotation_lag,dt);
    if(writer_capture)writer_enqueue(writer_snapshot(2,self,nullptr,dt,nullptr,nullptr,caller),call,1,false);
}
static void writer_flush() {
    if(!writer_capture && writer_wrong_thread)record("failed_writer_thread");
    if(route_failure){char event[80];sprintf_s(event,"failed_owner_resolution_contract_%ld",route_failure);record(event);}
    if(!writer_count)return;
    FILE* f=nullptr;
    if(_wfopen_s(&f,writer_path,L"ab")||!f){writer_io_failed=true;record("failed_writer_log_open");return;}
    for(unsigned i=0;i<writer_count;++i){const auto& r=writer_rows[i];
        int n=fprintf(f,"{\"seq\":%llu,\"call\":%llu,\"qpc\":%llu,\"thread\":%lu,\"kind\":%u,\"phase\":%u,\"valid\":%s,\"result\":%s,\"object\":\"%llx\",\"owner\":\"%llx\",\"pc\":\"%llx\",\"owner_pawn\":\"%llx\",\"destination_pawn\":\"%llx\",\"target\":\"%llx\",\"caller_rva\":\"%llx\",\"boom\":\"%llx\",\"additive\":%.9g,\"arm\":%.9g,\"base_arm\":%.9g,\"own_boom\":\"%llx\",\"own_valid\":%s,\"own_additive\":%.9g,\"cached\":%.9g,\"pitch\":%.9g,\"delta_pitch\":%.9g,\"dt\":%.9g,\"disabled\":%u,\"consume_enabled\":%s,\"socket\":%.9g,\"socket_out\":%.9g,\"socket_base\":%.9g,\"own_socket\":%.9g,\"index0_pawn\":\"%llx\",\"index0_boom\":\"%llx\",\"index0_additive\":%.9g,\"index0_socket\":%.9g,\"resolved_pawn\":\"%llx\",\"resolver_calls\":%u}\n",
          r.seq,r.call,r.qpc,r.thread,r.kind,r.phase,r.valid?"true":"false",r.result?"true":"false",r.object,r.owner,r.pc,r.owner_pawn,r.destination_pawn,r.target,r.caller,
          r.destination.object,r.destination.additive,r.destination.arm,r.destination.base_arm,r.owned.object,r.owned.valid?"true":"false",r.owned.additive,r.cached,r.pitch,r.delta,r.dt,r.disabled,r.destination.consume_enabled?"true":"false",r.destination.socket,r.destination.socket_out,r.destination.socket_base,r.owned.socket,r.index0_pawn,r.index0_boom.object,r.index0_boom.additive,r.index0_boom.socket,r.resolved_pawn,r.resolver_calls);
        if(n<0)writer_io_failed=true;
    }
    if(fclose(f))writer_io_failed=true;
    writer_count=0;
    if(writer_io_failed)record("failed_writer_log_write");
    if(writer_overflow)record("failed_writer_capacity");
    if(writer_wrong_thread)record("failed_writer_thread");
}
static bool writer_restore() {
    bool ok=route_restore();
    if(!ok)return false; // Keep wrapper context alive if call-site restoration failed.
    while(writer_slot_count){--writer_slot_count;unsigned i=writer_slot_count;
        ok=exchange(writer_slots[i],i?(void*)&writer_arm:(void*)&writer_pitch,
                     i?(void*)arm_original:(void*)pitch_original)&&ok;}
    writer_flush();writer_installed=false;
    record(ok?"writer_restored":"failed_writer_restore");return ok;
}
static bool writer_install() {
    wcscpy_s(writer_path,log_path);auto slash=wcsrchr(writer_path,L'\\');if(!slash)return false;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-writer_path),L"camera-writer.jsonl");
    writer_slots[0]=(void**)(base+0x26354f8+0x288);writer_slots[1]=(void**)(base+0x26317e0+0x520);
    pitch_original=(PitchCall)(base+0x737da0);arm_original=(ArmCall)(base+0x745f10);
    if(ptr((uintptr_t)writer_slots[0])!=(uintptr_t)pitch_original||ptr((uintptr_t)writer_slots[1])!=(uintptr_t)arm_original
       ||ptr(base+0x268eea8+0x748)!=base+0x1ad0c10
       ||ptr(base+0x26354f8+0x150)!=base+0x172e900
       ||ptr(base+0x26354f8+0x260)!=base+0x1730640){record("failed_writer_slot_pin");return false;}
    for(unsigned i=0;i<2;++i){
        if(!exchange(writer_slots[i],i?(void*)arm_original:(void*)pitch_original,i?(void*)&writer_arm:(void*)&writer_pitch)){
            if(ptr((uintptr_t)writer_slots[i])==(i?(uintptr_t)&writer_arm:(uintptr_t)&writer_pitch))++writer_slot_count;
            record("failed_writer_install");writer_restore();return false;}
        ++writer_slot_count;
    }
    writer_installed=true;record("writer_installed_two_class_slots");
    if(!route_install()){record("failed_owner_resolution_install");writer_restore();return false;}
    return true;
}
