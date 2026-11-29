-- Read-only endpoint evidence. No input automation or multiplayer success claim.
local n=0
local function valid(o) return o~=nil and o:IsValid() end
local function get(o,k) if valid(o) then return o:GetPropertyValue(k) end end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function ptr(o) return valid(o) and string.format('%X',o:GetAddress()) or '0' end
local function name(o) return valid(o) and o:GetFullName() or '' end
local function class(o) return valid(o) and o:GetClass():GetFName():ToString() or '' end
local function enc(v)
    if v==nil then return 'null' end
    if type(v)=='boolean' then return v and 'true' or 'false' end
    if type(v)=='number' then assert(v==v and math.abs(v)<1e20);return tostring(v) end
    if type(v)=='string' then return '"'..v:gsub('\\','\\\\'):gsub('"','\\"'):gsub('\n','\\n'):gsub('\r','\\r')..'"' end
    local a={};for k,x in pairs(v) do a[#a+1]=enc(k)..':'..enc(x) end
    return '{'..table.concat(a,',')..'}'
end
local function count(o,k) local a=get(o,k);return a and a:GetArrayNum() or 0 end
local function identity(pc)
    local pawn=get(pc,'Pawn');local camera=get(pc,'PlayerCameraManager');local ps=get(pc,'PlayerState')
    return {controller=ptr(pc),player_state=ptr(ps),pawn=ptr(pawn),camera=ptr(camera),
        pawn_controller=ptr(get(pawn,'Controller')),camera_controller=ptr(get(camera,'PCOwner')),
        input=ptr(get(pc,'PlayerInput')),player=ptr(get(pc,'Player')),
        controller_role=tonumber(get(pc,'Role')),pawn_role=valid(pawn) and tonumber(get(pawn,'Role')) or nil}
end

-- Required input evidence, at the unchanged endpoint cadence.
-- Detailed motion/actor sampling is available only as an explicit developer collector.
local function query(path,kind,o)
    local f=StaticFindObject(path);assert(valid(f),'missing measurement '..path)
    local p=f:Reflection():GetProperty('ReturnValue')
    assert(p and p:GetFullName():match('^'..kind..' '),'measurement signature '..path)
    return f(o)
end
local function measure_input(pc)
    local inp=get(pc,'PlayerInput');local comp=get(pc,'InputComponent')
    local r={input_outer=ptr(valid(inp) and inp:GetOuter() or nil),
        input_component=ptr(comp),input_component_owner=ptr(valid(comp) and query('/Script/Engine.ActorComponent:GetOwner','ObjectProperty',comp) or nil),
        move_ignored=query('/Script/Engine.Controller:IsMoveInputIgnored','BoolProperty',pc),
        look_ignored=query('/Script/Engine.Controller:IsLookInputIgnored','BoolProperty',pc)}
    return r
end

return function(development_measurements)
    assert(development_measurements==nil or type(development_measurements)=='function','invalid_development_collector')
    local context=assert(_G.StoryHostContext,'missing_host_context')
    local c=context.root();if not c then return end
    local active,connections=context.players(c)
    local gi,lp,pc,w,num=c.gi,c.lp,c.pc,c.world,1
    local driver=get(w,'NetDriver');local server=get(driver,'ServerConnection');local gm=get(w,'AuthorityGameMode')
    n=n+1
    local s={inventory_scope=context.scope,sequence=n,world=name(w),world_pointer=ptr(w),local_players=num,local_player=ptr(lp),
        driver=class(driver),server_connection=ptr(server),authority_game_mode=class(gm),
        client_connections=count(driver,'ClientConnections'),own=identity(pc)}
    local ok,m=pcall(development_measurements or measure_input,pc,w)
    if ok then s.measurement=m else s.measurement_error=tostring(m) end
    local players={}
    for _,o in ipairs(active) do
        local record=identity(o)
        if not same(o,pc) then record.connection=ptr(get(o,'Player')) end
        players[#players+1]=enc(record)
    end
    s.graph_connections={}
    for i,o in ipairs(connections) do s.graph_connections[tostring(i)]={connection=ptr(o),controller=ptr(get(o,'PlayerController')),children=0} end
    local line=enc(s);line=line:sub(1,-2)..',"players":['..table.concat(players,',')..']}'
    print('[StoryEndpoint] '..line..'\n')
end
