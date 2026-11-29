// Native-startup admission guard. Pure logic: does not own an Unreal search result.
// The transport delivers observations; only the process supervisor can acknowledge
// teardown. Lobby admission is deliberately insufficient to claim a client world.
#pragma once
#include <stdint.h>
namespace m2b {
enum class Phase { Idle, Admission, World, Connected, Closing, Closed, Blocked };
enum class Failure { None, InvalidTarget, Rejected, WrongLobby, WrongOwner,
    SelfJoin, NotMember, Timeout, Cancelled, Disconnected, WorldMismatch, Cleanup };
struct World {
    bool steam_driver, server_connection, authority_game_mode, campaign;
    unsigned local_players;
    bool controller_owned, pawn_owned, camera_owned, peer_verified;
    uint64_t peer;
};
struct Admission {
    Phase phase=Phase::Idle;
    Failure failure=Failure::None;
    uint64_t generation=0,lobby=0,owner=0,user=0,deadline=0,expiry=0;
    unsigned response=0,cleanup_requests=0;
    bool admitted=false;
    bool begin(uint64_t g,uint64_t l,uint64_t o,uint64_t u,uint64_t until,uint64_t now) {
        // Exactly one startup attempt per process. No retry using a stale callback.
        if(phase!=Phase::Idle || !g || !l || !o || !u || until<=now || until-now>300) return false;
        generation=g;lobby=l;owner=o;user=u;expiry=until;
        phase=Phase::Admission;deadline=(until<now+30?until:now+30);
        if(u==o) close(Failure::SelfJoin,now);
        return true;
    }
    void close(Failure why,uint64_t now) {
        if(phase==Phase::Idle || phase==Phase::Closing || phase==Phase::Closed || phase==Phase::Blocked) return;
        failure=why;phase=Phase::Closing;deadline=now+10;++cleanup_requests;
    }
    bool enter(uint64_t g,uint64_t l,unsigned result,uint64_t now) {
        if(g!=generation || phase!=Phase::Admission) return false;
        if(now>=deadline) {close(Failure::Timeout,now);return false;}
        if(l!=lobby) {close(Failure::WrongLobby,now);return false;}
        response=result;
        if(result!=1) {close(Failure::Rejected,now);return false;}
        admitted=true;return true;
    }
    bool identity(uint64_t g,uint64_t current_owner,bool local_member,uint64_t now) {
        if(g!=generation || !admitted || (phase!=Phase::Admission && phase!=Phase::World && phase!=Phase::Connected)) return false;
        if((phase!=Phase::Connected && now>=deadline)) {close(Failure::Timeout,now);return false;}
        if(!local_member) {close(Failure::NotMember,now);return false;}
        if(current_owner!=owner) {close(Failure::WrongOwner,now);return false;}
        if(phase==Phase::Admission) {phase=Phase::World;deadline=(expiry<now+30?expiry:now+30);}
        return true;
    }
    bool world(uint64_t g,const World& w,uint64_t now) {
        if(g!=generation || (phase!=Phase::World && phase!=Phase::Connected)) return false;
        if(phase==Phase::World && now>=deadline) {close(Failure::Timeout,now);return false;}
        const bool ok=w.steam_driver && w.server_connection && !w.authority_game_mode && w.campaign
            && w.local_players==1 && w.controller_owned && w.pawn_owned && w.camera_owned && w.peer_verified && w.peer==owner;
        if(!ok) {close(Failure::WorldMismatch,now);return false;}
        phase=Phase::Connected;return true;
    }
    void tick(uint64_t now) {
        if((phase==Phase::Admission || phase==Phase::World) && now>=deadline) close(Failure::Timeout,now);
        else if(phase==Phase::Closing && now>=deadline) {phase=Phase::Blocked;failure=Failure::Cleanup;}
    }
    void cleanup(bool callbacks_removed,bool process_exited) {
        // Unregistering an observer alone does NOT destroy the engine's session.
        if(phase==Phase::Closing && callbacks_removed && process_exited) phase=Phase::Closed;
    }
};
}
