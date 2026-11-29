-- Read-only UI state on the already verified native game thread. No new scheduler,
-- hooks, focus changes, input injection, pause mutation or close-menu fallback.
local last,ticks,keys=nil,0,nil
local input_probe=assert(package.loadlib('Mods/JoinStoryClient/result-observer.dll','observer_ui_input'))
local input_request='Mods/JoinStoryClient/ui-input-sample.txt'
local menu_route=dofile('Mods/JoinStoryClient/Scripts/menu_route.lua')
local ui_gate=assert(package.loadlib('Mods/JoinStoryClient/result-observer.dll','observer_ui_gate'))
local camera_state=dofile('Mods/JoinStoryClient/Scripts/camera_state.lua')
local stage="begin"
local function valid(o) return o and o:IsValid() end
local function get(o,k)
 if not valid(o) then return nil end
 local ok,v=pcall(function() return o:GetPropertyValue(k) end)
 if ok then return v end
end
local function id(o) return valid(o) and string.format('%X',o:GetAddress()) or '0' end
local function name(o) return valid(o) and o:GetFullName() or 'null' end
local function val(v) return v==nil and 'unknown' or tostring(v) end
local function query(path,fields,...)
 stage=path
 local f=StaticFindObject(path);assert(valid(f),'query missing '..path)
 for k,t in pairs(fields) do
  local p=f:Reflection():GetProperty(k)
  assert(p and p:GetFullName():match('^'..t..' '),'query signature '..k)
 end
 return f(...)
end
local function keymap()
 local s=StaticFindObject('/Script/Engine.Default__InputSettings')
 assert(valid(s),'InputSettings unavailable')
 local a=s:GetPropertyValue('ActionMappings');local found={}
 assert(a:GetArrayNum()<512,'unexpected action map size')
 for i=1,a:GetArrayNum() do
  local entry=a[i];local k=entry.Key.KeyName:ToString()
  if k=='Escape' or k=='RightMouseButton' then
   -- Pinned UE4SS accepts struct input as a table, not UScriptStruct userdata.
   found[k]={KeyName=entry.Key.KeyName}
   print('[UIState] BINDING key='..k..' action='..entry.ActionName:ToString()..'\n')
  end
 end
 assert(found.Escape and found.RightMouseButton,'expected keys unavailable')
 return found
end
return function()
 local stop=io.open('Mods/JoinStoryClient/cancel.txt','r');if stop then stop:close();return end
 if ui_gate(true)~=true then return end
 ticks=ticks+1
 local ok,err=pcall(function()
  local engine
  for _,e in ipairs(FindAllOf('GameEngine') or {}) do
   if valid(e) and not e:HasAnyFlags(0x30) then assert(not engine,'ambiguous engine');engine=e end
  end
  local gi=get(get(engine,'GameViewport'),'GameInstance');if not valid(gi) then return end
  local players=get(gi,'LocalPlayers');assert(players:GetArrayNum()==1,'UI requires one local player')
  local pc=get(players[1],'PlayerController');if not valid(pc) then return end
  local world=pc:GetWorld();local hud=get(pc,'MainHUDRef');local pause=get(hud,'PauseMenu')
  local gi_hud=get(gi,'MainHUDWidget');local menu_input=get(pc,'MenuInputComponent')
  local menu_owner
  if valid(menu_input) then
   menu_owner=query('/Script/Engine.ActorComponent:GetOwner',{ReturnValue='ObjectProperty'},menu_input)
   -- Written and consumed synchronously behind the existing owner-thread scheduler.
   local out=assert(io.open(input_request,'wb'))
   assert(out:write(tostring(ticks)..' '..id(pc)..' '..id(menu_input)..'\n'));out:close()
   assert(input_probe(true)==true,'native input snapshot rejected')
  end
  local function visible(o)
   if not valid(o) then return 'unknown' end
   return val(query('/Script/UMG.Widget:IsVisible',{ReturnValue='BoolProperty'},o))
  end
  local owner
  if valid(hud) then owner=get(query('/Script/UMG.Widget:GetOwningLocalPlayer',{ReturnValue='ObjectProperty'},hud),'PlayerController') end
  local paused=query('/Script/Engine.GameplayStatics:IsGamePaused',{WorldContextObject='ObjectProperty',ReturnValue='BoolProperty'},StaticFindObject('/Script/Engine.Default__GameplayStatics'),pc)
  stage='keymap';keys=keys or keymap();local down={}
  for _,key in ipairs({'Escape','RightMouseButton'}) do
   local seconds=query('/Script/Engine.PlayerController:GetInputKeyTimeDown',{Key='StructProperty',ReturnValue='FloatProperty'},pc,keys[key])
   down[key]=tonumber(seconds)>0
  end
  local move=query('/Script/Engine.Controller:IsMoveInputIgnored',{ReturnValue='BoolProperty'},pc)
  local look=query('/Script/Engine.Controller:IsLookInputIgnored',{ReturnValue='BoolProperty'},pc)
  local fields={probe_sequence=tostring(ticks),gi_hud=id(gi_hud),hud_equal=tostring(valid(gi_hud) and id(gi_hud)==id(hud)),
   menu_input=id(menu_input),menu_input_owner=id(menu_owner),world=name(world),pc=id(pc),hud=id(hud),hud_owner=id(owner),pause=id(pause),
   visible=visible(pause),state=val(get(pause,'CurrentState')),can_toggle=val(get(gi,'CanTogglePauseMenu')),
   paused=val(paused),move_ignored=val(move),look_ignored=val(look),
   cursor=val(get(pc,'bShowMouseCursor')),clicks=val(get(pc,'bEnableClickEvents')),
   escape_down=val(down.Escape),back_mouse_down=val(down.RightMouseButton),
   input_component=id(get(pc,'InputComponent')),player_input=id(get(pc,'PlayerInput')),
   input_mode='unknown_not_reflected'}
  menu_route(fields,pc)
  local rows={};for k,v in pairs(fields) do rows[#rows+1]=k..'='..v:gsub(' ','_') end;table.sort(rows)
  local line=table.concat(rows,' ')
  if line~=last or ticks%40==0 then print('[UIState] SAMPLE '..line..'\n');last=line end
  camera_state()
 end)
 if not ok then print('[UIState] ERROR stage='..stage..' '..tostring(err)..'\n') end
end
