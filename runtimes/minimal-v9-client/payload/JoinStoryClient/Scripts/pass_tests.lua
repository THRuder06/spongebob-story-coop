-- Execute the real pass implementation with fake objects only, before observers.
local factory=dofile('Mods/JoinStoryClient/Scripts/observation_pass.lua')
local real_find,real_static=FindAllOf,StaticFindObject
local ok,err=pcall(function()
 local a={IsValid=function() return true end};local b={IsValid=function() return true end}
 local queries,lookups=0,0
 local find=function() queries=queries+1;return {a,b} end
 local static=function() lookups=lookups+1;return a end
 FindAllOf,StaticFindObject=find,static
 local pass=factory(true,function() end)
 pass(function()
  local x=FindAllOf('PlayerController');assert(#x==2);x[1]=nil
  local y=FindAllOf('PlayerController');assert(#y==2 and y[1]==a and y[2]==b)
  assert(StaticFindObject('function')==a and StaticFindObject('function')==a)
 end)
 assert(queries==1 and lookups==1 and FindAllOf==find and StaticFindObject==static)
 pass(function() assert(#FindAllOf('PlayerController')==2);StaticFindObject('function') end)
 assert(queries==2 and lookups==2,'cross-pass cache')
 assert(not pcall(pass,function() error('deliberate consumer error') end))
 assert(FindAllOf==find and StaticFindObject==static,'restore on error')
 pass(function() assert(#FindAllOf('PlayerController')==2) end)
 assert(queries==3,'error retained cache')
 assert(not pcall(pass,function() pcall(FindAllOf,'x',true) end),'caught unsafe request must fail pass')
 FindAllOf=function() return {[2]=a} end
 assert(not pcall(pass,function() pcall(FindAllOf,'x') end),'sparse inventory must fail')
 local unknown=0;StaticFindObject=function() unknown=unknown+1;return nil end
 pass(function() StaticFindObject('missing');StaticFindObject('missing') end)
 assert(unknown==2,'negative lookup cached')
 FindAllOf=find;StaticFindObject=static
 pass(function() StaticFindObject('x');a.IsValid=function() return false end
  assert(not pcall(StaticFindObject,'x')) end)
end)
-- Last invalidation is deliberately fatal even when the consumer catches it.
FindAllOf,StaticFindObject=real_find,real_static
assert(not ok and tostring(err):find('cached static object invalidated',1,true),tostring(err))
print('[ObservationPassTest] PASS real_module_fake_objects only; errors_restored no_native_calls\n')
