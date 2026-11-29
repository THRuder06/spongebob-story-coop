-- Bounded UI action bot. Calls the game's own Start-button handler, no key injection.
local count,stage,before_saves=0,0,0
local function valid(o) return o and o:IsValid() end
local function log(s) print('[SettingsQA] '..s..'\n') end
local function fname(o) return valid(o) and o:GetFullName() or 'null' end
local function propcheck(path,fields)
 local f=StaticFindObject(path);assert(valid(f),'missing '..path)
 for k,t in pairs(fields) do assert(f:Reflection():GetProperty(k):GetFullName():match('^'..t..' '),'signature '..k) end
 return f
end
return function()
 count=count+1
 if count<35 or stage==4 then return end
 local engine
 for _,e in ipairs(FindAllOf('GameEngine') or {}) do if valid(e) and not e:HasAnyFlags(0x30) then assert(not engine);engine=e end end
 local gi=engine:GetPropertyValue('GameViewport'):GetPropertyValue('GameInstance')
 local a=gi:GetPropertyValue('LocalPlayers');assert(a:GetArrayNum()==1)
 local lp=a[1];local pc=lp:GetPropertyValue('PlayerController')
 assert(pc:GetWorld():GetFullName():find('SpongeBobHouse_P',1,true),'UI bot requires campaign')
 assert(gi:GetPropertyValue('HasLoadedUserSettings') and valid(gi:GetPropertyValue('SaveOptions')),'settings missing before UI')
 local query=propcheck('/Script/UMG.Widget:GetOwningLocalPlayer',{ReturnValue='ObjectProperty'})
 local hud
 for _,h in ipairs(FindAllOf('UMG_MainHud_C') or {}) do
  if valid(h) and not h:HasAnyFlags(0x30) and query(h):GetAddress()==lp:GetAddress() then assert(not hud,'ambiguous HUD');hud=h end
 end
 assert(valid(hud),'missing owned HUD')
 local menu=hud:GetPropertyValue('PauseMenu');assert(valid(menu))
 local visible=menu:IsVisible()
 if stage==0 then
  assert(count<105,'UI not ready in bounded window')
  if not gi:GetPropertyValue('CanTogglePauseMenu') then return end
  assert(not visible,'unexpected initially visible pause menu')
  log('START_ACTION_OPEN');hud:OnStartButtonPressed();stage=1
 elseif stage==1 then
  assert(visible,'native Start action did not open pause menu');log('MAP_VISIBLE');stage=2
 elseif stage==2 then
  before_saves=SettingsQASaveCount or 0;log('BACK_ACTION_CLOSE');hud:OnBackButtonPressed();stage=3
 elseif stage==3 then
  assert(not visible,'native Back action did not close pause menu')
  assert((SettingsQASaveCount or 0)==before_saves+1,'settings save must complete exactly once on UI close')
  log('MAP_CLOSED_SETTINGS_SAVE_OBSERVED');stage=4
 end
end
