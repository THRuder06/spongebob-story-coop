local result_tick=assert(package.loadlib('Mods/M2bNativeBridge/result-observer.dll','observer_tick'))
local result_cancel=assert(package.loadlib('Mods/M2bNativeBridge/result-observer.dll','observer_cancel'))
-- Read-only native calls run only on the game thread. No Lua C API dependency.
local root='Mods/M2bNativeBridge/'
local tick,err=package.loadlib(root..'bridge.dll','bridge_tick')
if not tick then print('[M2bNative] ERROR load '..tostring(err)..'\n');return end
local cancel=assert(package.loadlib(root..'bridge.dll','bridge_cancel'))
local pending,count,audited=false,0,false
local telemetry
do
    local f=io.open(root..'enable-client-observer.txt','r')
    if f then
        local s=f:read('*a');f:close();assert(s=='PASSIVE_TELEMETRY_ONLY\n')
        telemetry=dofile('Mods/M2bClientObserver/Scripts/telemetry.lua')
        print('[M2bNative] EMBEDDED_PASSIVE_TELEMETRY\n')
    end
end
print('[M2bNative] LOADED observation_only\n')
LoopAsync(500,function()
    if count>=250 then return true end
    if pending then return false end
    pending=true
    ExecuteInGameThread(function()
        count=count+1
        if count<160 then result_tick() elseif count==160 then result_cancel() end
        local f=io.open('Mods/M2bNativeBridge/client-status.json','r')
        if f then local status=f:read('*a');f:close();if status:find('"shutdown_required":true',1,true) then result_cancel() end end
        local ok,e=pcall(tick)
        if not ok then print('[M2bNative] ERROR '..tostring(e)..'\n');count=250 end
        if telemetry and count%2==0 then
            if telemetry() then telemetry=nil end
        end
        if not audited then
            local ready=io.open(root..'audit-ready.txt','r')
            if ready then
                ready:close();audited=true
                local audit_ok,audit_error=pcall(function()
                    local f=assert(io.open(root..'response.json','r'));local s=f:read('*a');f:close()
                    local r={}
                    for _,k in ipairs({'evidence','status','request','lobby_id','owner_id','local_user_id'}) do
                        r[k]=assert(s:match('"'..k..'"%s*:%s*"([%w_]+)"'))
                    end
                    r.members=tonumber(s:match('"members"%s*:%s*(%d+)'))
                    local a=dofile('Mods/JoinStory/Scripts/native_adapter.lua').from_verified_host_receipt(r,cancel)
                    local c=dofile('Mods/JoinStory/Scripts/join_policy.lua').new(a,os.time,'RUNTIME')
                    c:begin({opt_in=true,app_id='969990',build_id='5916469',host_id=r.owner_id,
                        session_id=r.lobby_id,request_id='audit-'..r.request,expires_at=os.time()+30})
                    assert(c.state=='CLOSED' and c.reason=='target_result_invalid' and a.joins==0 and a.cleanups==1)
                    assert(not io.open(root..'request.txt','r') and not io.open(root..'response.json','r'))
                    os.remove(root..'audit-ready.txt')
                    local out=assert(io.open(root..'audit-complete.txt','w'));out:write(r.request..'\n');out:close()
                    print('[M2bNative] POLICY_SELF_JOIN_REJECTED cleanup=1 native_join_calls=0\n')
                end)
                if not audit_ok then print('[M2bNative] ERROR audit '..tostring(audit_error)..'\n');cancel() end
            end
        end
        if count==250 then cancel() end
        pending=false
    end)
    return false
end)
