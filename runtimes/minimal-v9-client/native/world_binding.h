// Called synchronously after reflected observation on the existing game thread.
// No UObject virtual calls, network calls, retained pointers or memory writes.
// Exact-build peer layout is static-supported; a real remote peer is NOT tested.
#pragma once
#include "world_fields.h"
static uint64_t last_world_sequence;
static bool read_steam_peer(uintptr_t connection,uint64_t& peer) {
    uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),vt=0,address=0,avt=0,uid=0;
    unsigned char passthrough=1;
    return connection&&read(connection,vt)&&vt==base+0x250f978
        &&read(connection+0x1a00,passthrough)&&passthrough==0
        &&read(connection+0x110,address)&&address
        &&read(address,avt)&&avt==base+0x250a2c0
        &&read(address+8,uid)&&uid==base+0x250a120
        &&read(address+0x20,peer)&&peer!=0;
}
extern "C" __declspec(dllexport) int observer_world(void*) {
    if(!installed||finished||!deferred_enabled||!deferred_thread)return 0;
    if(GetCurrentThreadId()!=(DWORD)InterlockedCompareExchange(&deferred_thread,0,0)){
        admission.invalid_request();record("world_wrong_thread");return 0;
    }
    wchar_t path[MAX_PATH];wcscpy_s(path,log_path);
    auto slash=wcsrchr(path,L'\\');if(!slash)return 0;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"world-sample.txt");
    FILE* f=nullptr;if(_wfopen_s(&f,path,L"rb")||!f)return 0;
    char text[512]={};const size_t n=fread(text,1,sizeof(text)-1,f);
    const bool too_long=!feof(f);fclose(f);
    uint64_t v[12]={};
    if(too_long||!m2b::world_fields(text,n,v)||v[0]<=last_world_sequence){
        admission.invalid_request();record("world_snapshot_rejected");return 0;
    }
    last_world_sequence=v[0];uint64_t peer=0;
    const bool peer_read=read_steam_peer((uintptr_t)v[1],peer);
    const bool peer_matches=peer_read&&admission.guard.owner&&peer==admission.guard.owner;
    const bool roles=v[9]==2&&v[10]==2; // ROLE_AutonomousProxy for owning client.
    m2b::World w={v[3]!=0,v[1]!=0,v[4]!=0,v[5]!=0,(unsigned)v[2],
        v[6]!=0&&v[11]!=0&&roles,v[7]!=0&&roles,v[8]!=0,peer_matches,peer};
    const auto before=admission.guard.phase;const uint64_t now=(uint64_t)time(nullptr);
    const bool candidate=w.steam_driver&&w.server_connection&&!w.authority_game_mode
        &&w.campaign&&w.controller_owned&&w.pawn_owned&&w.camera_owned;
    // Allow native travel/loading to complete. Existing World deadline remains
    // armed. After Connected, missing/incorrect evidence fails immediately.
    if(before==m2b::Phase::Connected||(before==m2b::Phase::World&&candidate))
        admission.guard.world(admission.guard.generation,w,now);
    if(v[2]!=1&&(before==m2b::Phase::World||before==m2b::Phase::Connected))
        admission.guard.close(m2b::Failure::WorldMismatch,now);
    if(before!=admission.guard.phase)admission.write_status();
    AcquireSRWLockExclusive(&lock);
    f=nullptr;if(!_wfopen_s(&f,log_path,L"ab")&&f){
        fprintf(f,"{\"evidence\":\"RUNTIME_WORLD_BINDING\",\"event\":\"client_world_sample\",\"pid\":%lu,\"thread\":%lu,\"sequence\":%llu,\"local_players\":%llu,\"steam_driver\":%s,\"server_connection\":%s,\"authority_game_mode\":%s,\"campaign\":%s,\"controller_owned\":%s,\"pawn_owned\":%s,\"camera_owned\":%s,\"connection_controller_owned\":%s,\"controller_role\":%llu,\"pawn_role\":%llu,\"peer_layout_valid\":%s,\"peer\":\"%llu\",\"peer_matches_owner\":%s,\"phase\":%u,\"multiplayer_pass\":false}\n",
            GetCurrentProcessId(),GetCurrentThreadId(),v[0],v[2],v[3]?"true":"false",
            v[1]?"true":"false",v[4]?"true":"false",v[5]?"true":"false",
            v[6]?"true":"false",v[7]?"true":"false",v[8]?"true":"false",
            v[11]?"true":"false",v[9],v[10],peer_read?"true":"false",peer,
            peer_matches?"true":"false",(unsigned)admission.guard.phase);
        fclose(f);
    }ReleaseSRWLockExclusive(&lock);
    return 0;
}
