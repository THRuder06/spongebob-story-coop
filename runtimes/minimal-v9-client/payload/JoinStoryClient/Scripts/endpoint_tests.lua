-- Fake objects only. Compare raw inventory, reject incomplete discovery and prove
-- no cross-pass cache. Restore every global even on failure before touching game.
local old_find,old_static,old_print=FindAllOf,StaticFindObject,print
local ok,err=pcall(function()
 local next_id=100
 local function obj(label,props)
  next_id=next_id+1;local o={p=props or {},id=next_id,label=label}
  function o:IsValid() return true end
  function o:IsAnyClass() return false end
  function o:HasAnyFlags() return false end
  function o:GetAddress() return self.id end
  function o:GetPropertyValue(k) return self.p[k] end
  function o:GetWorld() return self.p.World end
  function o:GetFullName() return self.label end
  function o:GetClass() return self end
  function o:GetFName() return {ToString=function() return self.label end} end
  function o:GetOuter() return self.p.Outer end
  return o
 end
 local world=obj('World Fake');local pc=obj('PC',{Role=3,World=world})
 local lp=obj('LP',{PlayerController=pc});pc.p.Player=lp
 local array={lp,GetArrayNum=function() return 1 end}
 local gi=obj('GI',{LocalPlayers=array});world.p.OwningGameInstance=gi
 local viewport=obj('VP',{GameInstance=gi});local engine=obj('Engine',{GameViewport=viewport})
 pc.p.PlayerInput=obj('Input',{Outer=pc});pc.p.InputComponent=obj('Component',{Owner=pc})
 local unknown=obj('Unknown',{World=world,Role=3});local retired=obj('Retired',{World=world,Role=3})
 local list={pc,unknown,retired};local calls={};local output
 FindAllOf=function(c) calls[c]=(calls[c] or 0)+1;if c=='GameEngine' then return {engine} elseif c=='PlayerController' then return list elseif c=='PineappleCharacter' then return {} end;error('unexpected enumeration') end
 StaticFindObject=function(path)
  local f=obj('Function')
  function f:Reflection() return {GetProperty=function() return {GetFullName=function() return 'ObjectProperty ReturnValue' end} end} end
  return setmetatable(f,{__call=function(_,target)
   if path=='/Script/Engine.ActorComponent:GetOwner' then return target.p.Owner end
   error('fake unsupported measurement query')
  end})
 end
 print=function(s) output=s end
 local original=dofile('Mods/StoryEndpoint/Scripts/reference_v4.lua')
 local minimal=dofile('Mods/StoryEndpoint/Scripts/endpoint.lua')
 original();local prior=assert(output):match(',"players":(.*)')
 output=nil;calls={};minimal();local current=assert(output):match(',"players":(.*)')
 assert(prior==current,'complete_inventory_changed')
 assert(calls.PlayerController==1 and not calls.PineappleCharacter,'measurement_enumeration_leaked')
 assert(not output:find('"measurement"',1,true),'measurements_in_normal_runtime')
 local before=calls.PlayerController;list={pc};minimal();assert(calls.PlayerController==before+1,'cross_pass_cache')
 assert(not output:find('Unknown',1,true)) -- Identities are pointers; next explicit raw count tested below.
 list=nil;assert(not pcall(minimal),'nil_inventory_accepted')
 list={};assert(not pcall(minimal),'empty_inventory_accepted')
 list={unknown};assert(not pcall(minimal),'missing_local_accepted')
 list={pc};array.GetArrayNum=function() return 2 end;assert(not pcall(minimal),'extra_local_accepted');array.GetArrayNum=function() return 1 end
 pc.p.InputComponent.p.Owner=unknown;assert(not pcall(minimal),'foreign_input_owner_accepted');pc.p.InputComponent.p.Owner=pc
 pc.p.PlayerInput.p.Outer=unknown;assert(not pcall(minimal),'foreign_input_outer_accepted');pc.p.PlayerInput.p.Outer=pc
 local detail=dofile('Mods/StoryEndpoint/Scripts/development_measurements.lua');calls={};minimal(detail)
 assert(output:find('measurement_error',1,true),'optional_development_path_missing')
end)
FindAllOf,StaticFindObject,print=old_find,old_static,old_print
assert(ok,err)
print('[EndpointSeparation] FAKE_TESTS_PASS inventory_equal missing_empty_local_input_rejected fresh_each_pass optional_details\n')
