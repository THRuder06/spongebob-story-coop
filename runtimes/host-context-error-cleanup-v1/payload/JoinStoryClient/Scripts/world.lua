-- Reflected same-thread snapshot; no input, spawning, travel or networking calls.
-- The native reader immediately consumes this file before this callback returns.
local root='Mods/JoinStoryClient/'
local observe=assert(package.loadlib(root..'result-observer.dll','observer_world'))
local sequence=0
local function valid(o) return o~=nil and o:IsValid() end
local function read(o,k) if valid(o) then return o:GetPropertyValue(k) end end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function one(class)
    local found
    for _,o in ipairs(FindAllOf(class) or {}) do
        if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) then
            assert(not found,'ambiguous_'..class);found=o
        end
    end
    return found
end
local function bit(v) return v and 1 or 0 end
local function role(o)
    if not valid(o) then return 0 end
    local n=tonumber(read(o,'Role'));assert(n and n>=0 and n<=3,'invalid_role')
    return n
end
return function()
    local engine=one('GameEngine');local viewport=read(engine,'GameViewport')
    local gi=read(viewport,'GameInstance');if not valid(gi) then return end
    local players=read(gi,'LocalPlayers');if not players then return end
    local count=players:GetArrayNum();assert(count==1,'local_player_count_'..tostring(count))
    local lp=players[1];local pc=read(lp,'PlayerController');if not valid(pc) then return end
    local world=pc:GetWorld();assert(same(read(world,'OwningGameInstance'),gi),'world_gi_mismatch')
    local driver=read(world,'NetDriver');local connection=read(driver,'ServerConnection')
    local pawn=read(pc,'Pawn');local camera=read(pc,'PlayerCameraManager')
    local campaign=world:GetFullName():find('/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P',1,true)~=nil
    sequence=sequence+1
    local values={sequence,valid(connection) and connection:GetAddress() or 0,count,
        bit(valid(driver) and driver:GetClass():GetFullName()=='Class /Script/OnlineSubsystemSteam.SteamNetDriver'),
        bit(valid(read(world,'AuthorityGameMode'))),bit(campaign),bit(same(read(pc,'Player'),lp)),
        bit(same(read(pawn,'Controller'),pc)),bit(same(read(camera,'PCOwner'),pc)),
        role(pc),role(pawn),bit(same(read(connection,'PlayerController'),pc))}
    local words={};for _,v in ipairs(values) do words[#words+1]=string.format('%.0f',v) end
    local f=assert(io.open(root..'world-sample.txt','wb'));assert(f:write(table.concat(words,' ')..'\n'));f:close()
    observe()
end
