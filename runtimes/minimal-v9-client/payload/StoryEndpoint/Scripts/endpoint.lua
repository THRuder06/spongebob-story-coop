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

-- Only local input ownership remains here. Detailed motion/camera/actor
-- measurements are optional development functions, not a normal dependency.
local function input_ownership(pc)
 local inp=get(pc,'PlayerInput');local comp=get(pc,'InputComponent')
 local outer=valid(inp) and inp:GetOuter() or nil
 local owner
 if valid(comp) then
  local f=StaticFindObject('/Script/Engine.ActorComponent:GetOwner')
  assert(valid(f),'input_owner_function_missing')
  local prop=f:Reflection():GetProperty('ReturnValue')
  assert(prop and prop:GetFullName():match('^ObjectProperty '),'input_owner_signature')
  owner=f(comp);assert(same(owner,pc),'input_component_owner_mismatch')
 end
 if valid(inp) then assert(same(outer,pc),'input_outer_mismatch') end
 return {input_outer=ptr(outer),input_component=ptr(comp),input_component_owner=ptr(owner)}
end

return function(development_measurements)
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
    s.input_ownership=input_ownership(pc)
    if development_measurements then
        assert(type(development_measurements)=='function','invalid_development_collector')
        local ok,m=pcall(development_measurements,pc,w)
        if ok then s.measurement=m else s.measurement_error=tostring(m) end
    end
    local players={}
    local inventory=FindAllOf('PlayerController')
    assert(type(inventory)=='table' and #inventory>0,'controller_discovery_incomplete')
    local own_seen=false
    for _,o in ipairs(inventory) do
        if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) and same(o:GetWorld(),w) then
            if same(o,pc) then own_seen=true end
            players[#players+1]=enc(identity(o))
        end
    end
    assert(own_seen,'local_controller_missing_from_inventory')
    local line=enc(s);line=line:sub(1,-2)..',"players":['..table.concat(players,',')..']}'
    print('[StoryEndpoint] '..line..'\n')
end
