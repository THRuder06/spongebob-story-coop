-- Targeted Join Story controller. No Unreal, Steam, filesystem or networking APIs.
-- A native adapter must own/copy results and validate their provenance. This module
-- does not turn a Lua table, invite URL or display name into a native session result.
local M = {}
local C = {}; C.__index = C
local function finite(v)
    return type(v)=='number' and v==v and v>-math.huge and v<math.huge
end
local function token(v)
    return type(v)=='string' and #v>0 and #v<=128 and v:match('^[%w_:%-]+$') ~= nil
end
local function target_ok(t,now)
    return type(t)=='table' and t.opt_in==true and t.app_id=='969990'
        and t.build_id=='5916469' and token(t.host_id) and token(t.session_id)
        and token(t.request_id) and type(t.expires_at)=='number'
        and t.expires_at>now and t.expires_at<=now+300
end
function M.new(adapter, clock, evidence)
    assert(evidence=='SIMULATED' or evidence=='RUNTIME')
    assert(type(clock)=='function' and type(adapter)=='table')
    return setmetatable({adapter=adapter,clock=clock,evidence=evidence,state='IDLE',
        generation=0,events={},used={},cleanup_count=0},C)
end
function C:event(kind,reason)
    self.events[#self.events+1]={kind=kind,reason=reason,generation=self.generation,evidence=self.evidence}
end
function C:finish(reason)
    if self.state=='IDLE' or self.state=='BLOCKED' or self.state=='CLEANING' or self.state=='CLOSED' then return end
    self.state='CLEANING'; self.reason=reason; self.result=nil
    self.cleanup_count=self.cleanup_count+1
    self.cleanup_deadline=self.clock()+10
    self:event('CLEANUP',reason)
    local g=self.generation
    -- Adapter must cancel pending work, release copied results, unbind only its own
    -- delegates, and destroy/disconnect only the session owned by this generation.
    -- A late native success must be cleaned up by the adapter, never simply ignored.
    local ok,err=pcall(self.adapter.cleanup,self.adapter,g,function(success)
        if g~=self.generation or self.state~='CLEANING' then return end
        if success==true then self.state='CLOSED'; self:event('CLOSED',reason)
        else self.state='BLOCKED'; self:event('CLEANUP_FAILED','adapter_cleanup_failed') end
    end)
    if not ok then self.state='BLOCKED';self:event('CLEANUP_FAILED','adapter_exception') end
end
function C:begin(target)
    if self.state~='IDLE' and self.state~='CLOSED' then return false,'busy_or_blocked' end
    local now=self.clock()
    if not target_ok(target,now) then return false,'invalid_or_expired_target' end
    if self.used[target.request_id] then return false,'request_replay' end
    if self.adapter.evidence~=self.evidence then return false,'adapter_evidence_mismatch' end
    if self.adapter.available~=true then
        self.state='BLOCKED';self:event('BLOCKED','native_adapter_unavailable')
        return false,'native_adapter_unavailable'
    end
    self.used[target.request_id]=true
    self.generation=self.generation+1
    self.target={}
    for k,v in pairs(target) do self.target[k]=v end -- Do not retain caller-mutable intent.
    self.state='RESOLVING';self.deadline=math.min(target.expires_at,now+30)
    local g=self.generation
    self:event('RESOLVE','exact_target_only')
    local ok=pcall(self.adapter.resolve_exact,self.adapter,self.target,g,function(results,err)
        self:resolved(g,results,err)
    end)
    if not ok then self:finish('resolve_exception') end
    return self.state~='BLOCKED',self.state
end
function C:resolved(g,results,err)
    if g~=self.generation or self.state~='RESOLVING' then return false,'stale_callback' end
    if self.clock()>=self.deadline then self:finish('resolve_timeout');return false end
    if err~=nil then self:finish('resolve_failed');return false end
    if type(results)~='table' or getmetatable(results)~=nil then self:finish('invalid_results');return false end
    local entries=0
    for k in pairs(results) do
        if type(k)~='number' or k%1~=0 or k<1 or k>64 then self:finish('invalid_results');return false end
        entries=entries+1
    end
    for i=1,entries do
        if rawget(results,i)==nil then self:finish('invalid_results');return false end
    end
    local count,selected=0,nil
    for _,handle in ipairs(results) do
        local ok,d=pcall(self.adapter.describe,self.adapter,handle,g)
        if not ok or type(d)~='table' then self:finish('untrusted_result');return false end
        if d.host_id==self.target.host_id and d.session_id==self.target.session_id then
            if d.valid~=true or d.private~=true or d.app_id~=self.target.app_id
                or d.build_id~=self.target.build_id or d.source~='native_targeted'
                or d.generation~=g or d.owner_verified~=true or d.joinable~=true
                or not finite(d.expires_at) or d.expires_at<=self.clock()
                or d.local_user_id==self.target.host_id then
                self:finish('target_result_invalid');return false
            end
            count=count+1; selected=handle
        end
    end
    if count~=1 then self:finish(count==0 and 'target_not_found' or 'ambiguous_target');return false end
    self.result=selected;self.state='JOINING';self.deadline=math.min(self.target.expires_at,self.clock()+30)
    self:event('JOIN','one_exact_result')
    -- No address fallback, public search, first/last-result heuristic or manual travel.
    -- Adapter revalidates identity/liveness immediately before native invocation.
    local ok=pcall(self.adapter.join_exact,self.adapter,selected,self.target,g,function(status)
        self:joined(g,status)
    end)
    if not ok then self:finish('join_exception') end
    return true
end
function C:joined(g,status)
    if g~=self.generation or self.state~='JOINING' then return false,'stale_callback' end
    if self.clock()>=self.deadline then self:finish('join_timeout');return false end
    if status~='Success' then self:finish('join_failed:'..tostring(status));return false end
    self.state='AWAITING_WORLD';self.deadline=math.min(self.target.expires_at,self.clock()+30)
    self:event('JOIN_ACCEPTED','world_not_yet_verified');return true
end
function C:world(g,o)
    if g~=self.generation or (self.state~='AWAITING_WORLD' and self.state~='CONNECTED') then return false,'stale_callback' end
    if self.clock()>=self.deadline and self.state~='CONNECTED' then self:finish('travel_timeout');return false end
    if type(o)~='table' then self:finish('invalid_world_evidence');return false end
    local valid=o.evidence==self.evidence and o.host_id==self.target.host_id
        and o.session_id==self.target.session_id and o.peer_verified==true
        and o.local_players==1 and o.net_driver=='SteamNetDriver' and o.is_server==false
        and o.is_standalone==false and o.is_dedicated==false and o.server_connection==true
        and o.controller_owned==true and o.pawn_owned==true and o.camera_owned==true
        and o.map=='/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P'
    if not valid then self:finish('world_or_peer_mismatch');return false end
    self.state='CONNECTED';self:event('CONNECTED','target_and_client_world_verified');return true
end
function C:network_error(g,kind)
    if g~=self.generation then return false,'stale_callback' end
    self:finish('network_error:'..tostring(kind));return true
end
function C:cancel() self:finish('cancelled') end
function C:tick()
    local now=self.clock()
    if self.state=='CLEANING' and now>=self.cleanup_deadline then
        self.state='BLOCKED';self:event('CLEANUP_FAILED','cleanup_timeout')
    elseif (self.state=='RESOLVING' or self.state=='JOINING' or self.state=='AWAITING_WORLD') and now>=self.deadline then
        self:finish('timeout:'..self.state)
    end
end
M.valid_target=target_ok
return M
