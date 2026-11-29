-- Local native menu registration, separate from network/world pause. Called only
-- by the existing verified game-thread observer with freshly resolved objects.
local root='Mods/JoinStoryClient/'
local push=assert(package.loadlib(root..'result-observer.dll','observer_menu_push'))
local pop=assert(package.loadlib(root..'result-observer.dll','observer_menu_pop'))
local test=assert(package.loadlib(root..'result-observer.dll','observer_menu_selftest'))
local test_done=false
return function(s,role)
 local marker=io.open(root..'menu-route-test.txt','r')
 if marker then
  marker:close()
  if not test_done and s.world:find('/MainMenu/MainMenu_P',1,true) then
   assert(push(true)==nil,'unconnected production route admitted')
   assert(test(true)==true,'native registration selftest failed')
   print('[MenuRoute] IDENTITY_NATIVE_ROUNDTRIP no_remote_claim\n');test_done=true
  end
  return
 end
 -- Native entry additionally requires actual Connected admission. The Lua side
 -- restricts the operation to this local PC, its real HUD and menu component.
 local eligible=s.world:find('/SpongeBobHouse/SpongeBobHouse_P',1,true)
  and s.visible=='true' and s.paused=='false' and s.can_toggle=='true'
  and s.hud_equal=='true' and s.hud_owner==s.pc and s.menu_input_owner==s.pc
  and role==2
 if eligible then
  assert(push(true)==true,'native menu activation rejected')
 else
  assert(pop(true)==true,'native menu cleanup rejected')
 end
end
