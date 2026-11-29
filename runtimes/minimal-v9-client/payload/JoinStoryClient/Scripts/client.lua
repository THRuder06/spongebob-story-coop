-- Dedicated native client: one loop, one local player, no gameplay/input mutation.
local root='Mods/JoinStoryClient/'
local start=assert(package.loadlib(root..'result-observer.dll','observer_start_client'))
local pulse=assert(package.loadlib(root..'result-observer.dll','observer_client_pulse'))
local cancel=assert(package.loadlib(root..'result-observer.dll','observer_cancel'))
local dispatch=assert(package.loadlib(root..'result-observer.dll','observer_dispatch_gate'))
local world=dofile(root..'Scripts/world.lua')
local identity=assert(package.loadlib(root..'result-observer.dll','observer_identity'))
local save_guard=dofile(root..'Scripts/save_guard.lua')
local user_ready=dofile(root..'Scripts/user_ready.lua')
local settings_ready=dofile(root..'Scripts/settings_ready.lua')
local menu_runtime=dofile(root..'Scripts/menu_runtime.lua')
dofile(root..'Scripts/endpoint_tests.lua') -- Fake objects only; globals restored before native startup.
local endpoint=dofile('Mods/StoryEndpoint/Scripts/endpoint.lua')
-- Validate the existing bounded pass with fake objects before native startup.
dofile(root..'Scripts/pass_tests.lua')
local reuse_passes,reuse_queries,reuse_hits=0,0,0
local reuse=dofile(root..'Scripts/observation_pass.lua')(true,function(q,s,hq)
 reuse_passes=reuse_passes+1;reuse_queries=reuse_queries+q;reuse_hits=reuse_hits+hq
end)
local readiness_pulse,readiness_stats
local shared_menu_enums=0
local reuse_reported=false
local function report_reuse()
 if reuse_reported then return end;reuse_reported=true
 print('[DiscoveryReuse] FINAL passes='..reuse_passes..' queries='..reuse_queries..' enum_hits='..reuse_hits..'\n')
 print('[MenuDiscovery] FINAL shared_enums='..shared_menu_enums..'\n')
 local p,a,b,c=readiness_stats()
 print('[ReadinessDiscovery] FINAL pulses='..p..' startup='..a..' shared='..b..' mutation='..c..'\n')
end
local budget_file=assert(io.open(root..'budget-ticks.txt','r'))
local max_count=tonumber(budget_file:read('*a'));budget_file:close()
assert(max_count and max_count>=80 and max_count<=8400 and max_count%1==0,'invalid_budget')
local save_checked=false
readiness_pulse,readiness_stats=dofile(root..'Scripts/readiness_pulse.lua')(user_ready,settings_ready,reuse,world,endpoint)
start()
print('[JoinStoryClient] DEFERRED_ARMED_REQUESTED no_multiplayer_claim\n')
local pending,count=false,0
local dispatch_test=false
local marker=io.open(root..'dispatch-test.txt','r')
if marker then marker:close();dispatch_test=true end
LoopAsync(250,function()
    if count>=max_count then return true end
    if pending then return false end
    if dispatch_test and count>=8 then
        -- Test-only wrong-thread delivery: the native gate must return no value,
        -- and no UObject access or admission mutation follows this call.
        assert(dispatch(true)==nil,'native gate admitted async thread')
        print('[JoinStoryClient] DISPATCH_WRONG_THREAD_DEFERRED\n');dispatch_test=false
    end
    pending=true
    ExecuteInGameThread(function()
        -- UE4SS 3.0.1 drains this queue from ProcessEvent without checking the
        -- OS thread. Never touch UObjects or admission on an unverified thread.
        -- Literal true is the native C ABI gate's sole returned stack value.
        if dispatch(true)~=true then pending=false;return end
        local core_ok,core_error=pcall(function()
        local prepared_menu,menu_shared
        count=count+1
        local stop=io.open(root..'cancel.txt','r')
        if stop then stop:close();cancel();count=max_count
        else
            identity();pulse()
            if count%4==0 then
                local ok,err=pcall(function()
                    if not save_checked then save_guard();save_checked=true end
                    readiness_pulse(function()
                     local queried
                     prepared_menu,queried=menu_runtime.prepare();menu_shared=true
                     if queried then shared_menu_enums=shared_menu_enums+1 end
                    end) -- read only; apply below after snapshot destruction

                end)
                if not ok then
                    print('[JoinStoryClient] WORLD_ERROR '..tostring(err)..'\n')
                    cancel();count=max_count
                end
            end
        end
        if save_checked then
         if menu_shared then menu_runtime.apply(prepared_menu);prepared_menu=nil
         else menu_runtime.run() end
        end
        if count>=max_count then cancel();report_reuse();print('[JoinStoryClient] WATCHDOG_STOP\n') end
        end)
        -- A diagnostic exception must not strand the scheduler's pending latch.
        -- Still fail closed; cancel only on this already verified owner thread.
        if not core_ok then
            print('[JoinStoryClient] CORE_ERROR '..tostring(core_error)..'\n')
            local cleanup_ok,cleanup_error=pcall(cancel)
            print('[JoinStoryClient] OWNER_CANCEL_AFTER_ERROR returned='..tostring(cleanup_ok)..
                ' detail='..tostring(cleanup_error)..' native_events_required=true\n')
            count=max_count;report_reuse()
        end
        pending=false
    end)
    return false
end)
