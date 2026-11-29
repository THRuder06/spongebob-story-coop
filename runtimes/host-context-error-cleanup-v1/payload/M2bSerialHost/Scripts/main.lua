-- Single scheduler preserved; HostContext-v1 changes only the declared discovery scope.
-- One async queue / game-thread callback; no concurrent first registrations.
local native_loop,native_execute=LoopAsync,ExecuteInGameThread
local actions={}
LoopAsync=function(interval,fn)
    assert(type(fn)=='function' and interval>=500 and interval%500==0)
    actions[#actions+1]={period=interval/500,fn=fn,done=false}
end
local live_host=assert(package.loadlib('Mods/M2bNativeBridge/bridge.dll','bridge_live_host'))
local camera_tick=assert(package.loadlib('Mods/M2bNativeBridge/camera.dll','camera_tick'))
local camera_gate=assert(package.loadlib('Mods/M2bNativeBridge/camera.dll','observer_ui_gate'))
local error_cleanup=dofile('Mods/M2bSerialHost/Scripts/error_cleanup.lua')(camera_gate,camera_tick)
-- Explicit test-only startup marker; absent in ordinary gameplay. Never polled.
local selftest_file=io.open('Mods/M2bSerialHost/error-cleanup-selftest.txt','r')
local selftest=false
if selftest_file then
    assert(selftest_file:read('*a')=='HOST_ERROR_CLEANUP_SELFTEST\n');selftest_file:close();selftest=true
end
local session_pulses=0
_G.StoryHostContext=dofile('Mods/StoryEndpoint/Scripts/session_context.lua')
dofile('Mods/M2aHost/Scripts/main.lua')
dofile('Mods/M2bSessionAnchor/Scripts/main.lua')
dofile('Mods/M2bNativeBridge/Scripts/main.lua')
local endpoint=dofile('Mods/StoryEndpoint/Scripts/endpoint.lua')
LoopAsync(1000,function()
    -- Flush bounded native observations in this existing owner-thread action.
    -- No extra scheduler, worker thread or reflection hook.
    camera_tick();live_host()
    endpoint()
    if selftest then
        session_pulses=session_pulses+1
        if session_pulses>=150 and camera_gate(true)==true then
            error('HOST_ERROR_CLEANUP_SELFTEST') -- never pretend the remote PC failed
        end
    end
    return false
end)
LoopAsync=native_loop
local pending,step,stalls=false,0,0
local fatal=false
print('[SerialHost] REGISTERED actions='..#actions..' single_scheduler\n')
native_loop(500,function()
    if fatal then return true end
    if pending then
        stalls=stalls+1
        if stalls>30 then print('Error: serial game-thread callback timeout\n');return true end
        return false
    end
    local live=false
    for _,a in ipairs(actions) do if not a.done then live=true end end
    if not live then return true end
    pending=true;stalls=0
    native_execute(function()
        if fatal then pending=false;return end
        step=step+1
        -- Already executing inside the single real game-thread callback.
        ExecuteInGameThread=function(fn) fn() end
        local ok,err=pcall(function()
            for _,a in ipairs(actions) do
                if not a.done and step%a.period==0 then a.done=a.fn()==true end
            end
        end)
        ExecuteInGameThread=native_execute
        if not ok then
            fatal=true
            for _,a in ipairs(actions) do a.done=true end
            -- Latch/stop first. Try cleanup before publishing the fatal line that
            -- permits immediate supervisor close. No wait/retry or session resume.
            local cleaned,status,detail=pcall(error_cleanup)
            print('Error: serial callback '..tostring(err)..'\n')
            pcall(function()
                print('[SerialHostCleanup] original_failure_preserved=true status='..
                    tostring(cleaned and status or 'helper_error')..' detail='..
                    tostring(cleaned and detail or status):gsub('[\r\n]',' ')..
                    ' native_events_required=true\n')
            end)
        end
        pending=false
    end)
    return false
end)
