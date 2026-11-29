-- Intentionally fail closed. No fake Steam service, raw ABI call, public search,
-- proxy activation guess, or generated ClientTravel URL is implemented here.
-- Replace only after the owning invite-result lifecycle and hook ABI are proven.
local M={
    evidence='RUNTIME', available=false,
    blocker='Native invite result ownership, exact identity extraction, callback binding and cancellation bridge are not implemented',
}
-- Observation binding only: a descriptor is not an FOnlineSessionSearchResult.
-- The host-audit path can prove a target and reject self-join; it cannot invoke a
-- remote native join. The startup handoff is prepared separately, never forged.
function M.from_verified_host_receipt(r,release)
    assert(r.status=='own_host_verified_callback' and r.owner_id==r.local_user_id)
    assert(r.evidence=='RUNTIME_STEAM_API' and r.members==1 and type(release)=='function')
    local a={available=true,evidence='RUNTIME',joins=0,cleanups=0}
    local handle={receipt=r}
    function a:resolve_exact(t,g,cb)
        self.g=g
        if t.host_id~=r.owner_id or t.session_id~=r.lobby_id then cb(nil,'target_mismatch');return end
        self.expires=t.expires_at;cb({handle})
    end
    function a:describe(h,g)
        if h~=handle or g~=self.g then return nil end
        return {valid=true,private=true,app_id='969990',build_id='5916469',host_id=r.owner_id,
            session_id=r.lobby_id,source='native_targeted',generation=g,owner_verified=true,
            joinable=true,expires_at=self.expires,local_user_id=r.local_user_id}
    end
    function a:join_exact(_,_,_,cb)
        self.joins=self.joins+1;cb('NativeStartupHandoffNotExecuted')
    end
    function a:cleanup(_,cb) self.cleanups=self.cleanups+1;release();cb(true) end
    return a
end
return M
