-- Resume the shipped PC menu settings lifecycle before releasing any invitation.
-- No SaveOptions fabrication, flag mutation, graphics constants or save suppression.
local requested,ready=false,false
local function valid(o) return o and o:IsValid() end
return function()
 if ready then return true end
 local engine
 for _,e in ipairs(FindAllOf('GameEngine') or {}) do
  if valid(e) and not e:HasAnyFlags(0x30) then assert(not engine,'ambiguous settings engine');engine=e end
 end
 if not engine then return false end
 local viewport=engine:GetPropertyValue('GameViewport');if not valid(viewport) then return false end
 local gi=viewport:GetPropertyValue('GameInstance');if not valid(gi) then return false end
 local players=gi:GetPropertyValue('LocalPlayers');assert(players:GetArrayNum()==1,'settings requires one local player')
 local user=gi:GetPropertyValue('UserHandler');if not valid(user) or not user:HasUser() then return false end
 local loaded=gi:GetPropertyValue('HasLoadedUserSettings')
 if not requested and not loaded then
  local pc=players[1]:GetPropertyValue('PlayerController');if not valid(pc) then return false end
  local world=pc:GetWorld();assert(world:GetFullName():find('MainMenu_P',1,true),'settings must load before travel')
  local menus={}
  for _,m in ipairs(FindAllOf('MainMenu_P_C') or {}) do
   if valid(m) and not m:HasAnyFlags(0x30) and m:GetWorld():GetAddress()==world:GetAddress() then menus[#menus+1]=m end
  end
  assert(#menus==1,'settings requires unique active menu')
  local show=StaticFindObject('/Game/Maps/MainMenu/MainMenu_P.MainMenu_P_C:DoShowMainMenu')
  assert(valid(show),'normal menu function missing')
  requested=true;print('[StoryCoop] SETTINGS_NORMAL_MENU_REQUEST\n');show(menus[1]);return false
 end
 if not loaded then return false end
 local options=gi:GetPropertyValue('SaveOptions');assert(valid(options),'loaded flag without settings object')
 assert(options:GetClass():GetFName():ToString()=='SaveOptions_C','unexpected settings class')
 ready=true;print('[StoryCoop] SETTINGS_READY\n');return true
end
