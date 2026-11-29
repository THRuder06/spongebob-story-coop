// OFFLINE mocked UObject/world graph and executable relay tests. No game, Steam or saves.
#include "camera.cpp"
#include <assert.h>
#include <initializer_list>
static uintptr_t fake_world,local_pawn,remote_pawn,pawn_class;
static unsigned original_calls=0,lookup_calls=0;
static void* fake_class(){return (void*)pawn_class;}
static void* fake_world_getter(void* p){return (void*)ptr((uintptr_t)p+0x40);}
static void* fake_lookup(void* world,int index){assert((uintptr_t)world==fake_world&&index==0);++lookup_calls;return (void*)local_pawn;}
static void put(uintptr_t a,uintptr_t v){memcpy((void*)a,&v,8);}
static void putf(uintptr_t a,float v){memcpy((void*)a,&v,4);}
static float getf(uintptr_t a){float v=0;assert(read(a,v));return v;}
static void jump(uintptr_t address,uintptr_t target){unsigned char code[14]={0xff,0x25,0,0,0,0};memcpy(code+6,&target,8);memcpy((void*)address,code,14);}
static unsigned obj_index=0;
static uintptr_t obj(uintptr_t offset,uintptr_t vt=0,uintptr_t klass=0){
    auto p=base+offset;put(p,vt);put(p+0x10,klass);int i=++obj_index;memcpy((void*)(p+0xc),&i,4);
    put(base+0x11000+24*i,p);return p;
}
static bool native_pitch_mock(void* self,void* target,float dt,Rotation* rotation,Rotation* delta){
    assert(target==(void*)0x1234&&dt==.25f);++original_calls;
    auto pawn=(uintptr_t)route_character((void*)fake_world,0);auto boom=ptr(pawn+0x670);
    // Known deterministic contributions; this is NOT emulation of proprietary curves.
    putf((uintptr_t)self+0x60,1.25f);putf(boom+0x2a0,getf(boom+0x2a0)+1.25f);
    putf(boom+0x2b8,getf(boom+0x2b8)+2.5f);
    rotation->pitch+=delta->pitch;delta->pitch=0;return false;
}
static void native_arm_mock(void* self,bool trace,bool location,bool rotation,float dt){
    assert(trace&&!location&&rotation&&dt==.125f);++original_calls;auto p=(uintptr_t)self;
    putf(p+0x218,getf(p+0x2bc)+getf(p+0x2a0));putf(p+0x224,getf(p+0x2d4)+getf(p+0x2b8));
    putf(p+0x2a0,0);putf(p+0x2b8,0);
}
int wmain(int argc,wchar_t** argv){
    assert(argc==2);wchar_t folder[MAX_PATH];swprintf_s(folder,L"%s\\resolution-test-%llu",argv[1],GetTickCount64());
    assert(CreateDirectoryW(folder,nullptr));swprintf_s(log_path,L"%s\\camera-lifecycle.jsonl",folder);
    swprintf_s(writer_path,L"%s\\camera-writer.jsonl",folder);
    base=(uintptr_t)VirtualAlloc(nullptr,0x3400000,MEM_RESERVE|MEM_COMMIT,PAGE_EXECUTE_READWRITE);assert(base);
    owner_thread=GetCurrentThreadId();put(base+0x331f7a8+0x10,base+0x10000);put(base+0x10000,base+0x11000);
    int total=100;memcpy((void*)(base+0x331f7a8+0x24),&total,4);
    auto pc_class=obj(0x1000);pawn_class=obj(0x2000);fake_world=obj(0x3000);
    for(auto cls:{pc_class,pawn_class}){int depth=0;memcpy((void*)(cls+0x38),&depth,4);put(cls+0x30,cls+0x100);put(cls+0x100,cls+0x30);}
    put(base+0x32cafd0,pc_class);
    jump(base+0x7e0080,(uintptr_t)&fake_class);jump(base+0x164c7d0,(uintptr_t)&fake_world_getter);jump(base+0x188fd50,(uintptr_t)&fake_lookup);
    uintptr_t mods[2]={},pcs[2]={},cams[2]={},pawns[2]={},booms[2]={};
    for(unsigned i=0;i<2;++i){auto start=0x20000+i*0x10000;
        pcs[i]=obj(start,base+0x2631d50,pc_class);cams[i]=obj(start+0x2000,base+0x268eea8);
        pawns[i]=obj(start+0x4000,base+0x2640340,pawn_class);booms[i]=obj(start+0x6000,base+0x26317e0);
        mods[i]=obj(start+0x8000,base+0x26354f8);
        put(mods[i]+0x30,cams[i]);put(cams[i]+0x240,pcs[i]);put(cams[i]+0x108,pcs[i]);put(pcs[i]+0x2d8,cams[i]);
        put(pcs[i]+0x270,pawns[i]);put(pawns[i]+0x278,pcs[i]);put(pawns[i]+0x670,booms[i]);put(booms[i]+0x20,pawns[i]);
        for(auto actor:{pcs[i],cams[i],pawns[i]}){put(actor+0x20,fake_world);put(actor+0x40,fake_world);put(ptr(actor)+0x150,base+0x164c7d0);}
        putf(booms[i]+0x2bc,650);putf(booms[i]+0x2d4,100);*(unsigned char*)(booms[i]+0xaf)=2;
    }
    local_pawn=pawns[0];remote_pawn=pawns[1];character_lookup=&fake_lookup;
    auto local=route_prepare(mods[0]),remote=route_prepare(mods[1]);assert(local.valid&&remote.valid);
    {RouteScope a(local);assert(route_character((void*)fake_world,0)==(void*)local_pawn);
     {RouteScope b(remote);assert(route_character((void*)fake_world,0)==(void*)remote_pawn);}assert(route_context==&local);}
    assert(!route_context&&local.calls==1&&remote.calls==1&&!route_failure);
    // Real wrapper + real snapshot/attribution around mocked original work.
    pitch_original=&native_pitch_mock;arm_original=&native_arm_mock;Rotation r={10,20,30},d={5,6,7};
    for(unsigned i=0;i<2;++i){
        auto untouched=getf(booms[1-i]+0x2a0);assert(!writer_pitch((void*)mods[i],(void*)0x1234,.25f,&r,&d));
        assert(getf(booms[i]+0x2a0)==1.25f&&getf(booms[i]+0x2b8)==2.5f&&getf(booms[1-i]+0x2a0)==untouched);
        auto& after=writer_rows[writer_count-1];assert(after.valid&&after.resolved_pawn==pawns[i]&&after.resolver_calls==1&&after.destination.object==booms[i]);
        writer_arm((void*)booms[i],true,false,true,.125f);
        assert(getf(booms[i]+0x218)==651.25f&&getf(booms[i]+0x224)==102.5f&&getf(booms[i]+0x2a0)==0&&getf(booms[i]+0x2b8)==0);
    }
    assert(original_calls==4&&writer_count==8&&!route_failure&&!route_context);
    // Invalid owner, reciprocal camera, Pawn owner, component outer, world and lifetime.
    struct Change{uintptr_t address;uintptr_t bad;};
    Change changes[]={{cams[1]+0x240,0},{cams[1]+0x108,pcs[0]},{pcs[1]+0x2d8,cams[0]},
      {pawns[1]+0x278,pcs[0]},{booms[1]+0x20,pawns[0]},{pawns[1]+0x40,0},{pcs[1]+0x270,0}};
    for(auto change:changes){auto old=ptr(change.address);put(change.address,change.bad);assert(!route_prepare(mods[1]).valid);put(change.address,old);}
    int pi=0;read(pawns[1]+0xc,pi);auto flags=base+0x11000+24*pi+8;*(unsigned*)flags=0x20000000;assert(!route_prepare(mods[1]).valid);*(unsigned*)flags=0;
    RouteContext invalid;{RouteScope a(invalid);assert(route_character((void*)fake_world,0)==(void*)local_pawn);}assert(route_failure==2);route_failure=0;
    owner_thread+=1;assert(route_character((void*)fake_world,0)==(void*)local_pawn);assert(route_failure==1);owner_thread=GetCurrentThreadId();route_failure=0;
    remote=route_prepare(mods[1]);{RouteScope a(remote);route_character((void*)fake_world,0);route_character((void*)fake_world,0);}assert(route_failure==3);route_failure=0;
    int32_t disp=0;assert(route_rel32(0x100000000,0x100000100,disp)&&disp==251);assert(!route_rel32(0x100000000,0x200000000,disp));
    const unsigned char pin[16]={0,0x48,0x8b,0xc8,0x33,0xd2,0xe8,0x35,0x7e,0x15,1,0x48,0x8b,0xf8,0x48,0x85};
    assert(!route_install());memcpy((void*)(base+0x737f10),pin,16);
    const unsigned char controller_pin[]={0x48,0x8b,0x81,0x78,0x02,0,0,0x49,0x89,0,0xc3};memcpy((void*)(base+0x1dac095),controller_pin,sizeof(controller_pin));
    assert(route_install()&&route_installed);remote=route_prepare(mods[1]);
    {RouteScope a(remote);assert(((CharacterLookup)route_relay)((void*)fake_world,0)==(void*)remote_pawn);} // Executes actual RX relay ABI.
    unsigned char wrong[16];memcpy(wrong,route_original,16);wrong[0]=1;
    assert(!route_exchange(route_site,wrong,route_original)&&memcmp((void*)route_site,route_patch,16)==0);
    assert(route_restore()&&!route_installed&&memcmp((void*)route_site,pin,16)==0);
    writer_flush();assert(!writer_io_failed&&!writer_overflow);
    puts("PASS OFFLINE ONLY: local/remote real-pointer resolution, scoped nesting, invalid ownership/world/lifetime, wrong thread/duplicate call failure, arm+socket attribution/consume/reset, original ABI/once/result, rel32 bounds, wrong pin/CAS rejection, executable RX relay, atomic call restoration.");
}
