// Bridge between engine-owned result observations and the admission guard.
// Never fabricates a native result, consumes a Steam call result, or starts a join.
#pragma once
#include "admission.h"
#include "request_fields.h"
#include <time.h>
struct AdmissionBinding {
    m2b::Admission guard;
    wchar_t request[MAX_PATH]={},status[MAX_PATH]={};
    bool consumed=false;
    uint64_t last_owner=0;bool member=false;
    uint64_t last_identity_poll=0;
    void invalid_request(){consumed=true;guard.phase=m2b::Phase::Blocked;
        guard.failure=m2b::Failure::InvalidTarget;write_status();}
    void write_status() {
        FILETIME clock;GetSystemTimeAsFileTime(&clock);ULARGE_INTEGER utc;utc.LowPart=clock.dwLowDateTime;utc.HighPart=clock.dwHighDateTime;
        FILE* f=nullptr;wchar_t temp[MAX_PATH];swprintf_s(temp,L"%s.tmp",status);
        if(!_wfopen_s(&f,temp,L"wb")&&f){
            fprintf(f,"{\"evidence\":\"RUNTIME_ADMISSION_BINDING\",\"pid\":%lu,\"utc_ms\":%llu,\"generation\":\"%llu\",\"phase\":%u,\"failure\":%u,\"lobby_id\":\"%llu\",\"expected_owner\":\"%llu\",\"observed_owner\":\"%llu\",\"local_user\":\"%llu\",\"local_member\":%s,\"response\":%u,\"shutdown_required\":%s,\"multiplayer_pass\":false}\n",
                GetCurrentProcessId(),(utc.QuadPart-116444736000000000ULL)/10000,guard.generation,(unsigned)guard.phase,(unsigned)guard.failure,
                guard.lobby,guard.owner,last_owner,guard.user,member?"true":"false",guard.response,
                guard.phase==m2b::Phase::Closing||guard.phase==m2b::Phase::Blocked?"true":"false");
            fclose(f);MoveFileExW(temp,status,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);
        }
    }
    void init(HMODULE mod){wchar_t p[MAX_PATH];DWORD n=GetModuleFileNameW(mod,p,MAX_PATH);
        if(!n||n>=MAX_PATH)return;auto slash=wcsrchr(p,L'\\');if(!slash)return;slash[1]=0;
        swprintf_s(request,L"%sclient-request.txt",p);swprintf_s(status,L"%sclient-status.json",p);}
    bool interfaces(void*& user,void*& match){uintptr_t base=(uintptr_t)GetModuleHandleW(nullptr),u=0,m=0;
        if(!read(base+0x3041108,u)||!read(base+0x3041120,m)||!u||!m)return false;
        user=(void*)u;match=(void*)m;return true;}
    void tick(){
        if(!request[0])return;
        uint64_t now=(uint64_t)time(nullptr);
        if(!consumed){
            FILE* f=nullptr;if(_wfopen_s(&f,request,L"rb")||!f)return;
            // Private launcher IPC, strictly numeric bounded fields, one use.
            char text[256]={};size_t n=fread(text,1,255,f);bool too_long=!feof(f);fclose(f);
            if(too_long||!n){invalid_request();return;}
            uint64_t fields[5]={};
            if(!m2b::request_fields(text,n,fields)){invalid_request();return;}
            uint64_t g=fields[0],pid=fields[1],expires=fields[2],lobby=fields[3],owner=fields[4];
            if(pid!=GetCurrentProcessId()||expires<=now||expires-now>300){invalid_request();return;}
            void* user=nullptr;void* match=nullptr;if(!interfaces(user,match))return;
            auto get_user=(uint64_t(*)(void*))GetProcAddress(GetModuleHandleW(L"steam_api64.dll"),"SteamAPI_ISteamUser_GetSteamID");
            if(!get_user)return;
            uint64_t id=get_user(user);if(!id)return;
            consumed=true;guard.begin(g,lobby,owner,id,expires,now);write_status();
        }
        auto before=guard.phase;guard.tick(now);
        if((guard.phase==m2b::Phase::World||guard.phase==m2b::Phase::Connected)&&now!=last_identity_poll){
            last_identity_poll=now;verify_identity(now);
        }
        if(before!=guard.phase)write_status();
    }
    void completed(void* task){
        if(guard.phase!=m2b::Phase::Admission)return;
        uintptr_t p=(uintptr_t)task;uint64_t requested=0,result=0;unsigned response=0;LONG done=0,success=0;
        if(!read(p+0x18,done)||!read(p+0x1c,success)||!read(p+0x50,requested)||!read(p+0x58,result)||!read(p+0x68,response)||done!=1)return;
        uint64_t now=(uint64_t)time(nullptr);
        if(requested!=guard.lobby){guard.close(m2b::Failure::WrongLobby,now);write_status();return;}
        // Failed GetAPICallResult can leave payload undefined. Do not consume it.
        if(success!=1){guard.close(m2b::Failure::Rejected,now);write_status();return;}
        if(!guard.enter(guard.generation,result,response,now)){write_status();return;}
        verify_identity(now);write_status();
    }
    void verify_identity(uint64_t now){
        if(!guard.admitted)return;
        void* user=nullptr;void* match=nullptr;if(!interfaces(user,match)){guard.close(m2b::Failure::Disconnected,now);return;}
        HMODULE s=GetModuleHandleW(L"steam_api64.dll");
        auto count=(int(*)(void*,uint64_t))GetProcAddress(s,"SteamAPI_ISteamMatchmaking_GetNumLobbyMembers");
        auto by_index=(uint64_t(*)(void*,uint64_t,int))GetProcAddress(s,"SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex");
        auto owner=(uint64_t(*)(void*,uint64_t))GetProcAddress(s,"SteamAPI_ISteamMatchmaking_GetLobbyOwner");
        if(!count||!by_index||!owner){guard.close(m2b::Failure::Disconnected,now);return;}
        int n=count(match,guard.lobby);member=false;
        if(n>0&&n<=2)for(int i=0;i<n;++i)if(by_index(match,guard.lobby,i)==guard.user)member=true;
        last_owner=member?owner(match,guard.lobby):0;
        guard.identity(guard.generation,last_owner,member,now);
    }
    void cancel(){guard.close(m2b::Failure::Cancelled,(uint64_t)time(nullptr));if(consumed)write_status();}
};
