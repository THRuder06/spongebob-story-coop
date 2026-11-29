-- Readiness observation never initializes or retains a UObject. Initialization
-- resolves the full chain again after the caller has discarded its snapshot.
local requested=false
local function valid(o) return o~=nil and o:IsValid() end
local function resolve()
 local engine
 for _,o in ipairs(FindAllOf('GameEngine') or {}) do
  if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) then
   assert(not engine,'ambiguous_user_engine');engine=o
  end
 end
 if not valid(engine) then return end
 local viewport=engine:GetPropertyValue('GameViewport');if not valid(viewport) then return end
 local gi=viewport:GetPropertyValue('GameInstance');if not valid(gi) then return end
 local players=gi:GetPropertyValue('LocalPlayers')
 assert(players and players:GetArrayNum()==1,'user_requires_one_local_player')
 local user=gi:GetPropertyValue('UserHandler');if not valid(user) then return end
 return user
end
local function observe()
 local user=resolve();if not valid(user) then return 'unavailable' end
 local has=user:HasUser();local online=user:CanPlayOnline()
 print('[JoinStoryClient] USER_STATE has_user='..tostring(has)..' can_play_online='..tostring(online)..'\n')
 if not requested and not (has and online) then return 'initialize' end
 return 'observed'
end
local function initialize()
 local user=resolve();if not valid(user) then return end
 -- Recheck current state on freshly resolved objects; never trust a prior object
 -- or readiness value across the mutation boundary.
 local has=user:HasUser();local online=user:CanPlayOnline()
 if not requested and not (has and online) then
  requested=true
  print('[JoinStoryClient] USER_INITIALIZE_REQUESTED\n')
  user:UpdateCurrentUser()
 end
end
return {observe=observe,initialize=initialize}
