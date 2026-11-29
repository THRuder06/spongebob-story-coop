-- Diagnostic scheduling workaround. Existing mod logic runs unmodified.
-- One async queue / game-thread callback; no concurrent first registrations.
local native_loop,native_execute=LoopAsync,ExecuteInGameThread
local actions={}
LoopAsync=function(interval,fn)
    assert(type(fn)=='function' and interval>=500 and interval%500==0)
    actions[#actions+1]={period=interval/500,fn=fn,done=false}
end
dofile('Mods/M2aHost/Scripts/main.lua')
dofile('Mods/M2bSessionAnchor/Scripts/main.lua')
dofile('Mods/M2bNativeBridge/Scripts/main.lua')
local endpoint=dofile('Mods/StoryEndpoint/Scripts/endpoint.lua')
LoopAsync(1000,function() endpoint();return false end)
LoopAsync=native_loop
local pending,step,stalls=false,0,0
print('[SerialHost] REGISTERED actions='..#actions..' single_scheduler\n')
native_loop(500,function()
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
            print('Error: serial callback '..tostring(err)..'\n')
            for _,a in ipairs(actions) do a.done=true end
        end
        pending=false
    end)
    return false
end)
