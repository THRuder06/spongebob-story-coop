-- Read-only anchors for the external observer; no session calls or memory writes.
local done,pending,ticks=false,false,0
local function valid(o) return o and o:IsValid() end
LoopAsync(1000,function()
    ticks=ticks+1
    if done or ticks>100 then return true end
    if pending then return false end
    pending=true
    ExecuteInGameThread(function()
        local ok,err=pcall(function()
            for _,gi in pairs(FindAllOf('PINE_GameInstance') or {}) do
                if valid(gi) and not gi:HasAnyFlags(0x30) then
                    local arr=gi:GetPropertyValue('LocalPlayers')
                    if arr and arr:GetArrayNum()==1 then
                        local lp=arr[1];local pc=lp:GetPropertyValue('PlayerController')
                        if valid(pc) then
                            local w=pc:GetWorld();local ps=pc:GetPropertyValue('PlayerState')
                            if valid(w) and valid(ps) and w:GetFullName():find('SpongeBobHouse_P',1,true)
                                and w:GetPropertyValue('OwningGameInstance'):GetAddress()==gi:GetAddress() then
                                print(string.format('[M2bAnchor] HOST GI=%X LP=%X PC=%X PS=%X WORLD=%X\n',
                                    gi:GetAddress(),lp:GetAddress(),pc:GetAddress(),ps:GetAddress(),w:GetAddress()))
                                done=true
                            end
                        end
                    end
                end
            end
        end)
        if not ok then print('[M2bAnchor] ERROR '..tostring(err)..'\n');done=true end
        pending=false
    end)
    return false
end)
