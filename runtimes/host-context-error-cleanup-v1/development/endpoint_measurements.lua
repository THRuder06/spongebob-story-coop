-- Read-only endpoint evidence. No input automation or multiplayer success claim.
local n=0
local function valid(o) return o~=nil and o:IsValid() end
local function get(o,k) if valid(o) then return o:GetPropertyValue(k) end end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function ptr(o) return valid(o) and string.format('%X',o:GetAddress()) or '0' end
local function name(o) return valid(o) and o:GetFullName() or '' end
local function class(o) return valid(o) and o:GetClass():GetFName():ToString() or '' end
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

return measure
