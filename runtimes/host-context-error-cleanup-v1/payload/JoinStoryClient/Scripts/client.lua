-- Dedicated native client: one loop, one local player, no gameplay/input mutation.
local root='Mods/JoinStoryClient/'
local start=assert(package.loadlib(root..'result-observer.dll','observer_start_client'))
local pulse=assert(package.loadlib(root..'result-observer.dll','observer_client_pulse'))
local cancel=assert(package.loadlib(root..'result-observer.dll','observer_cancel'))
local world=dofile(root..'Scripts/world.lua')
local identity=assert(package.loadlib(root..'result-observer.dll','observer_identity'))
local save_guard=dofile(root..'Scripts/save_guard.lua')
local endpoint=dofile('Mods/StoryEndpoint/Scripts/endpoint.lua')
local budget_file=assert(io.open(root..'budget-ticks.txt','r'))
local max_count=tonumber(budget_file:read('*a'));budget_file:close()
assert(max_count and max_count>=80 and max_count<=3600 and max_count%1==0,'invalid_budget')
local save_checked=false
start()
print('[JoinStoryClient] DEFERRED_ARMED_REQUESTED no_multiplayer_claim\n')
local pending,count=false,0
LoopAsync(250,function()
    if count>=max_count then return true end
    if pending then return false end
    pending=true
    ExecuteInGameThread(function()
        count=count+1
        local stop=io.open(root..'cancel.txt','r')
        if stop then stop:close();cancel();count=max_count
        else
            identity();pulse()
            if count%4==0 then
                local ok,err=pcall(function()
                    if not save_checked then save_guard();save_checked=true end
                    world();endpoint()
                end)
                if not ok then
                    print('[JoinStoryClient] WORLD_ERROR '..tostring(err)..'\n')
                    cancel();count=max_count
                end
            end
        end
        if count>=max_count then cancel();print('[JoinStoryClient] WATCHDOG_STOP\n') end
        pending=false
    end)
    return false
end)
