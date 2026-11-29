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

-- Actual read-only values, sampled on the existing game-thread endpoint pulse.
local function query(path,kind,o)
    local f=StaticFindObject(path);assert(valid(f),'missing measurement '..path)
    local p=f:Reflection():GetProperty('ReturnValue')
    assert(p and p:GetFullName():match('^'..kind..' '),'measurement signature '..path)
    return f(o)
end
local function vector(v) return {x=v.X,y=v.Y,z=v.Z} end
local function rotation(v) return {pitch=v.Pitch,yaw=v.Yaw,roll=v.Roll} end
local function measure(pc,w)
    local cam=get(pc,'PlayerCameraManager');local pawn=get(pc,'Pawn')
    local inp=get(pc,'PlayerInput');local comp=get(pc,'InputComponent')
    local r={input_outer=ptr(valid(inp) and inp:GetOuter() or nil),
        input_component=ptr(comp),input_component_owner=ptr(valid(comp) and query('/Script/Engine.ActorComponent:GetOwner','ObjectProperty',comp) or nil),
        move_ignored=query('/Script/Engine.Controller:IsMoveInputIgnored','BoolProperty',pc),
        look_ignored=query('/Script/Engine.Controller:IsLookInputIgnored','BoolProperty',pc)}
    if valid(pawn) then
        r.position=vector(query('/Script/Engine.Actor:K2_GetActorLocation','StructProperty',pawn))
        r.rotation=rotation(query('/Script/Engine.Actor:K2_GetActorRotation','StructProperty',pawn))
    end
    if valid(cam) then
        local cache=get(cam,'CameraCachePrivate');assert(cache,'camera cache missing')
        r.camera_rotation=rotation(cache.POV.Rotation);r.camera_cache_time=cache.TimeStamp
    end
    local pawns={};local size=0
    for _,p in ipairs(FindAllOf('PineappleCharacter') or {}) do
        if valid(p) and not p:HasAnyFlags(0x30) and same(p:GetWorld(),w) then
            size=size+1;assert(size<=8,'measurement pawn bound')
            pawns[ptr(p)]={pawn=ptr(p),player_state=ptr(get(p,'PlayerState')),controller=ptr(get(p,'Controller')),
                role=tonumber(get(p,'Role')),position=vector(query('/Script/Engine.Actor:K2_GetActorLocation','StructProperty',p))}
        end
    end
    r.pawns=pawns;return r
end

return function()
    local engines={}
    for _,o in ipairs(FindAllOf('GameEngine') or {}) do
        if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) then engines[#engines+1]=o end
    end
    assert(#engines<=1,'ambiguous_engine');if #engines==0 then return end
    local gi=get(get(engines[1],'GameViewport'),'GameInstance');local arr=get(gi,'LocalPlayers')
    if not arr then return end
    local num=arr:GetArrayNum();assert(num==1,'extra_local_player');local lp=arr[1]
    local pc=get(lp,'PlayerController');if not valid(pc) then return end
    local w=pc:GetWorld();assert(same(get(w,'OwningGameInstance'),gi),'world_gi_mismatch')
    local driver=get(w,'NetDriver');local server=get(driver,'ServerConnection');local gm=get(w,'AuthorityGameMode')
    n=n+1
    local s={sequence=n,world=name(w),world_pointer=ptr(w),local_players=num,local_player=ptr(lp),
        driver=class(driver),server_connection=ptr(server),authority_game_mode=class(gm),
        client_connections=count(driver,'ClientConnections'),own=identity(pc)}
    local ok,m=pcall(measure,pc,w)
    if ok then s.measurement=m else s.measurement_error=tostring(m) end
    local players={}
    for _,o in ipairs(FindAllOf('PlayerController') or {}) do
        if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) and same(o:GetWorld(),w) then
            players[#players+1]=enc(identity(o))
        end
    end
    local line=enc(s);line=line:sub(1,-2)..',"players":['..table.concat(players,',')..']}'
    print('[StoryEndpoint] '..line..'\n')
end
