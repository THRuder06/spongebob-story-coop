-- Passive bounded state samples. No UFunction invocation, hooks, setters or input.
-- Called inside the preserved serial host endpoint action, not a new scheduler.
local calls=0
local function valid(o)
    if o==nil then return false end
    local ok,v=pcall(function() return o:IsValid() end);return ok and v
end
local function get(o,k)
    if not valid(o) then return nil end
    local ok,v=pcall(function() return o:GetPropertyValue(k) end)
    if ok then return v end
end
local function value(v)
    if v==nil then return 'unknown:nil' end
    if type(v)=='number' or type(v)=='boolean' or type(v)=='string' then return tostring(v) end
    if valid(v) then return v:GetFullName() end
    local ok,s=pcall(function() return v:ToString() end)
    if ok then return tostring(s) end
    return 'null_or_unreadable'
end
local function emit(scope,key,v)
    print('[StateProbe] sample='..calls..' scope='..scope..' key='..key..' value='..value(v)..'\n')
end
local function fields(scope,o,keys)
    emit(scope,'object',o)
    for _,k in ipairs(keys) do emit(scope,k,get(o,k)) end
end
local function objects(cls,limit)
    local r={}
    for _,o in ipairs(FindAllOf(cls) or {}) do
        if valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) then
            r[#r+1]=o;if #r>=limit then break end
        end
    end
    return r
end
return function()
    calls=calls+1
    if calls~=1 and calls~=8 and calls~=12 and calls~=20 and calls~=30 then return end
    local ok,err=pcall(function()
        for i,gi in ipairs(objects('PINE_GameInstance',1)) do
            fields('gi'..i,gi,{'SaveOptions','DefaultOptions','HasLoadedUserSettings','Default_Gamma','Default_SFXVolume','Default_MusicVolume','Default_SpeechVolume','CurrentSaveSlot','SaveManager','UserHandler'})
            fields('save_options',get(gi,'SaveOptions'),{'Gamma','SFXVolume','MusicVolume','SpeechVolume'})
            local opts=get(gi,'SaveOptions')
            local read_ok,address=pcall(function() return opts:GetAddress() end)
            emit('save_options','address',read_ok and tostring(address) or 'unknown')
        end
        for _,e in ipairs(objects('GameEngine',1)) do fields('engine',e,{'DisplayGamma'}) end
        for i,pc in ipairs(objects('PINE_PlayerController',2)) do
            fields('pc'..i,pc,{'Player','Pawn','PlayerCameraManager','PostProcessControllerComponent'})
            fields('camera'..i,get(pc,'PlayerCameraManager'),{'PCOwner','StartCameraProfile','TemporaryReplacedCameraProfile','DefaultFOV'})
            local cam=get(pc,'PlayerCameraManager')
            for _,key in ipairs({'ModifierList','ActiveCameraProfileControllers'}) do
                local a=get(cam,key)
                if a then
                    local good,num=pcall(function() return a:GetArrayNum() end)
                    if good then
                        emit('camera'..i,key..'.count',num)
                        for j=1,math.min(num,8) do emit('camera'..i,key..'.'..j,a[j]) end
                    else emit('camera'..i,key..'.count','unknown:not_array') end
                end
            end
        end
        for i,v in ipairs(objects('PostProcessVolume',8)) do
            fields('volume'..i,v,{'bEnabled','bUnbound','BlendWeight','Priority'})
            local settings=get(v,'Settings')
            if settings then
                for _,k in ipairs({'AutoExposureBias','AutoExposureMinBrightness','AutoExposureMaxBrightness','AutoExposureMethod','bOverride_AutoExposureBias','bOverride_AutoExposureMinBrightness','bOverride_AutoExposureMaxBrightness'}) do
                    local good,x=pcall(function() return settings[k] end)
                    if good then emit('volume'..i,k,x) else emit('volume'..i,k,nil) end
                end
            end
        end
        emit('probe','complete',true)
    end)
    if not ok then emit('probe','read_error',tostring(err)) end
end
