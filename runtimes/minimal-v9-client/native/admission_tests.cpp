#include "admission.h"
#include "request_fields.h"
#include "world_fields.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
using namespace m2b;
static unsigned checks;
static void check(bool ok) {++checks;if(!ok){fprintf(stderr,"FAIL check=%u\n",checks);exit(1);}}
static Admission started(){Admission a;check(a.begin(1,456,123,789,300,100));return a;}
static World valid(){return {true,true,false,true,1,true,true,true,true,123};}
int main(){
    {uint64_t f[12]={};const char* good="1 0 1 0 1 0 1 0 1 3 0 0\n";
        check(world_fields(good,strlen(good),f));check(f[1]==0&&f[2]==1&&f[9]==3);
        const char* bad[]={"0 0 1 0 1 0 1 0 1 3 0 0", "1 0 1 0 1 0 1 0 1 4 0 0",
            "1 0 1 0 1 0 1 0 2 3 0 0", "1 0 9 0 1 0 1 0 1 3 0 0",
            "1 9223372036854775808 1 0 1 0 1 0 1 3 0 0", "1 -1 1 0 1 0 1 0 1 3 0 0",
            "1 00 1 0 1 0 1 0 1 3 0 0", "1 0 1 0 1 0 1 0 1 3 0 0 1",
            "1 0 1 0 1 0 1 0 1 3 0", ""};
        for(auto s:bad)check(!world_fields(s,strlen(s),f));
    }
    {uint64_t f[5]={};const char* good="1 123 456 789 9223372036854775807\r\n";
        check(request_fields(good,strlen(good),f));check(f[4]==INT64_MAX);
        const char* bad[]={"01 2 3 4 5","1 2 3 4 0","1 2 3 4 9223372036854775808",
            "1 4294967296 3 4 5","1 2 3 4 5 6","1  2 3 4 5","1 2 3 4 +5",
            "1 2 3 4 5\nx","1 2 3 4",""};
        for(auto s:bad)check(!request_fields(s,strlen(s),f));
    }
    {Admission a;check(!a.begin(1,456,123,789,100,100));check(!a.begin(1,456,123,789,401,100));check(!a.begin(0,456,123,789,200,100));}
    {auto a=started();check(!a.identity(1,123,true,101));check(!a.world(1,valid(),101));check(a.phase==Phase::Admission);}
    {auto a=started();check(a.enter(1,456,1,101));check(a.identity(1,123,true,102));check(a.phase==Phase::World);check(a.world(1,valid(),103));check(a.phase==Phase::Connected);a.tick(500);check(a.phase==Phase::Connected);}
    {auto a=started();check(!a.enter(2,456,1,101));check(a.phase==Phase::Admission);check(!a.enter(1,999,1,101));check(a.failure==Failure::WrongLobby);}
    for(unsigned code=2;code<=11;++code){auto a=started();check(!a.enter(1,456,code,101));check(a.failure==Failure::Rejected);check(a.response==code);}
    {auto a=started();a.enter(1,456,1,101);check(!a.identity(1,999,true,102));check(a.failure==Failure::WrongOwner);}
    {auto a=started();a.enter(1,456,1,101);check(!a.identity(1,123,false,102));check(a.failure==Failure::NotMember);}
    {Admission a;check(a.begin(1,456,123,123,200,100));check(a.failure==Failure::SelfJoin);}
    {auto a=started();a.tick(130);check(a.failure==Failure::Timeout);check(!a.enter(1,456,1,131));}
    {auto a=started();a.close(Failure::Cancelled,101);a.close(Failure::Cancelled,102);check(a.cleanup_requests==1);a.cleanup(true,false);check(a.phase==Phase::Closing);check(!a.enter(1,456,1,102));a.cleanup(true,true);check(a.phase==Phase::Closed);check(!a.begin(2,456,123,789,200,103));}
    {auto a=started();a.close(Failure::Cancelled,101);a.tick(111);check(a.phase==Phase::Blocked);}
    for(unsigned i=0;i<10;++i){auto a=started();a.enter(1,456,1,101);a.identity(1,123,true,102);auto w=valid();
        switch(i){case 0:w.steam_driver=false;break;case 1:w.server_connection=false;break;case 2:w.authority_game_mode=true;break;case 3:w.campaign=false;break;case 4:w.local_players=2;break;case 5:w.controller_owned=false;break;case 6:w.pawn_owned=false;break;case 7:w.camera_owned=false;break;case 8:w.peer_verified=false;break;case 9:w.peer=999;break;}
        check(!a.world(1,w,103));check(a.failure==Failure::WorldMismatch);
    }
    {auto a=started();a.enter(1,456,1,101);a.identity(1,123,true,102);a.world(1,valid(),103);check(!a.identity(1,999,true,104));check(a.failure==Failure::WrongOwner);}
    // Connected health remains enforced after the short initial ticket expires.
    {auto a=started();a.enter(1,456,1,101);a.identity(1,123,true,102);a.world(1,valid(),103);
        for(uint64_t now=104;now<=1903;++now){a.tick(now);check(a.identity(1,123,true,now));check(a.world(1,valid(),now));}
        check(a.phase==Phase::Connected);auto bad=valid();bad.camera_owned=false;
        check(!a.world(1,bad,1904));check(a.failure==Failure::WorldMismatch);
    }
    printf("SIMULATED admission checks=%u PASS native_calls=0 multiplayer_pass=false\n",checks);
}
