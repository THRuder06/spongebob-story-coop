-- Passive effective camera and boom snapshots on the existing owner-thread gate.
-- No hook/scheduler, setters, collision queries, synthetic input or native patches.
local sequence=0
local stage="begin"
local function valid(o)
 if o==nil then return false end
 local ok,v=pcall(function() return o:IsValid() end);return ok and v
end
local function get(o,k)
 if not valid(o) then return nil end
 local ok,v=pcall(function() return o:GetPropertyValue(k) end);if ok then return v end
end
local function id(o) return valid(o) and string.format('%X',o:GetAddress()) or '0' end
local function str(v) return v==nil and 'unknown' or tostring(v) end
local function vec(v)
 if not v then return 'unknown' end
 local ok,s=pcall(function() return string.format('%.4f,%.4f,%.4f',v.X,v.Y,v.Z) end)
 return ok and s or 'unknown'
end
local function query(path,kind,o)
 stage=path
 local f=StaticFindObject(path);assert(valid(f),'missing query '..path)
 local p=f:Reflection():GetProperty('ReturnValue')
 assert(p and p:GetFullName():match('^'..kind..' '),'return signature '..path)
 return f(o)
end
local function optional(path,kind,o)
 if not valid(o) then return nil end
 local ok,v=pcall(query,path,kind,o);if ok then return v end
end
local function nested(o,property,member,submember)
 local v=get(o,property);if not v then return nil end
 local ok,r=pcall(function() return submember and v[member][submember] or v[member] end)
 if ok then return r end
end
local function identity_list(o,property)
 local a=get(o,property);if not a then return 'unknown' end
 local ok,result=pcall(function()
  local count=a:GetArrayNum();assert(count<=16,'camera array bound '..property)
  local t={};for i=1,count do t[#t+1]=id(a[i])..':'..id(get(a[i],'CameraOwner'))..':'..str(get(a[i],'Alpha')) end
  return tostring(count)..'/'..table.concat(t,',')
 end)
 return ok and result or 'unknown:not_array'
end
local function emit(kind,fields)
 fields.sequence=sequence;local parts={}
 for k,v in pairs(fields) do parts[#parts+1]=k..'='..str(v):gsub('%s','_') end;table.sort(parts)
 print('[CameraState] '..kind..' '..table.concat(parts,' ')..'\n')
end
return function()
 sequence=sequence+1
 local ok,err=pcall(function()
  local engine
  for _,e in ipairs(FindAllOf('GameEngine') or {}) do
   if valid(e) and not e:HasAnyFlags(0x30) then assert(not engine,'ambiguous engine');engine=e end
  end
  local gi=get(get(engine,'GameViewport'),'GameInstance');if not valid(gi) then return end
  local players=get(gi,'LocalPlayers');assert(players:GetArrayNum()==1,'local player count')
  local own=get(players[1],'PlayerController');if not valid(own) then return end
  local world=own:GetWorld();local w=id(world)
  local function same_world(o) return valid(o) and id(o:GetWorld())==w end
  local controllers={own}
  for _,pc in ipairs(FindAllOf('PINE_PlayerController') or {}) do
   if not pc:HasAnyFlags(0x30) and same_world(pc) and id(pc)~=id(own) then controllers[#controllers+1]=pc end
  end
  assert(#controllers<=4,'controller bound')
  local driver=get(world,'NetDriver');local connections=get(driver,'ClientConnections')
  emit('WORLD',{world=world:GetFullName(),world_id=w,local_pc=id(own),controllers=#controllers,
   server_connection=id(get(driver,'ServerConnection')),client_connections=connections and connections:GetArrayNum() or 0})
  for _,pc in ipairs(controllers) do
   local cam=get(pc,'PlayerCameraManager');local pawn=get(pc,'Pawn')
   if valid(cam) then
    local loc=optional('/Script/Engine.PlayerCameraManager:GetCameraLocation','StructProperty',cam) or nested(cam,'CameraCachePrivate','POV','Location')
    local fov=optional('/Script/Engine.PlayerCameraManager:GetFOVAngle','FloatProperty',cam) or nested(cam,'CameraCachePrivate','POV','FOV')
    assert(vec(loc)~='unknown' and type(fov)=='number','effective camera metrics unavailable at '..stage)
    -- Exact-build UE4SS path GetViewTarget is unresolved (runtime probe pinned).
    -- Preserve its existing reflected fallback; no camera behavior is changed.
    local target=nested(cam,'ViewTarget','Target')
    local boom=get(pawn,'CameraBoom');local follow=get(pawn,'FollowCamera');local profile=get(cam,'ActiveCameraProfile')
    emit('CAMERA',{pc=id(pc),local_pc=tostring(id(pc)==id(own)),pawn=id(pawn),camera=id(cam),
     owner=id(get(cam,'PCOwner')),actor_owner=id(get(cam,'Owner')),view_target=id(target),
     location=vec(loc),fov=fov,line_of_sight_channel=get(cam,'LineOfSightProbeChannel'),line_of_sight_size=get(cam,'LineOfSightProbeSize'),pawn_location=vec(optional('/Script/Engine.Actor:K2_GetActorLocation','StructProperty',pawn)),
     target_location=vec(optional('/Script/Engine.Actor:K2_GetActorLocation','StructProperty',target)),
     cache_time=nested(cam,'CameraCachePrivate','TimeStamp'),cache_fov=nested(cam,'CameraCachePrivate','POV','FOV'),
     last_cache_time=nested(cam,'LastFrameCameraCachePrivate','TimeStamp'),last_cache_fov=nested(cam,'LastFrameCameraCachePrivate','POV','FOV'),
     last_cache_location=vec(nested(cam,'LastFrameCameraCachePrivate','POV','Location')),
     profile=id(profile),profile_name=valid(profile) and profile:GetFullName() or 'null',profile_fov=get(profile,'FieldOfView'),
     profile_arm=nested(profile,'FollowCamInfo','TargetArmLength'),temporary_profile=id(get(cam,'TemporaryReplacedCameraProfile')),
     modifiers=identity_list(cam,'ModifierList'),profile_controllers=identity_list(cam,'ActiveCameraProfileControllers'),
     boom=id(boom),boom_class=valid(boom) and boom:GetClass():GetFullName() or 'null',follow_camera=id(follow),
     arm=get(boom,'TargetArmLength'),base_arm=get(boom,'BaseTargetArmLength'),probe_channel=get(boom,'ProbeChannel'),
     probe_size=get(boom,'ProbeSize'),collision_enabled=get(boom,'bDoCollisionTest'),
     collision_fix=optional('/Script/Engine.SpringArmComponent:IsCollisionFixApplied','BoolProperty',boom),
     unfixed=vec(optional('/Script/Engine.SpringArmComponent:GetUnfixedCameraPosition','StructProperty',boom)),
     boom_location=vec(optional('/Script/Engine.SceneComponent:K2_GetComponentLocation','StructProperty',boom)),
     follow_location=vec(optional('/Script/Engine.SceneComponent:K2_GetComponentLocation','StructProperty',follow)),
     socket_offset=vec(get(boom,'SocketOffset')),target_offset=vec(get(boom,'TargetOffset'))})
   end
  end
  local n=0
  for _,pawn in ipairs(FindAllOf('PineappleCharacter') or {}) do
   if not pawn:HasAnyFlags(0x30) and same_world(pawn) then
    n=n+1;assert(n<=8,'pawn bound')
    emit('PAWN',{pawn=id(pawn),controller=id(get(pawn,'Controller')),role=get(pawn,'Role'),
      location=vec(optional('/Script/Engine.Actor:K2_GetActorLocation','StructProperty',pawn))})
   end
  end
 end)
 if not ok then print('[CameraState] ERROR stage='..stage..' '..tostring(err)..'\n') end
end
