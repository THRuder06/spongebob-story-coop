-- HOST_CONTEXT_V1: active session scope, NOT a complete steady UObject inventory.
-- Only scalar names/addresses persist. Every wrapper is reacquired on the existing
-- serial owner-thread callback; no raw address is ever dereferenced by this module.
local M={scope='active_session_graph_v1'}
local seed,engine_class,gi_key,house_key,driver_key
local audited={}
local function valid(o) return o~=nil and o:IsValid() end
local function eligible(o) return valid(o) and not o:IsAnyClass() and not o:HasAnyFlags(0x30) end
local function get(o,k) assert(valid(o),'context_invalid_owner_'..k);return o:GetPropertyValue(k) end
local function same(a,b) return valid(a) and valid(b) and a:GetAddress()==b:GetAddress() end
local function key(o) assert(eligible(o),'context_invalid_object');return o:GetFullName()..'@'..string.format('%X',o:GetAddress()) end
local function array(o,k,limit)
    local a=get(o,k);assert(a,'context_missing_array_'..k)
    local n=a:GetArrayNum();assert(type(n)=='number' and n%1==0 and n>=0 and n<=limit,'context_array_bounds_'..k)
    return a,n
end
local function full(class)
    local result={};local objects=FindAllOf(class)
    assert(objects==nil or type(objects)=='table','context_bad_inventory_'..class)
    for _,o in ipairs(objects or {}) do if eligible(o) then result[#result+1]=o end end
    return result
end
function M.root()
    local engine
    if not seed then
        local all=full('GameEngine');assert(#all<=1,'context_ambiguous_engine')
        if #all==0 then return nil end -- startup only, before binding
        engine=all[1]
        seed=assert(engine:GetFullName():match('^%S+ (/.+)$'),'context_engine_path')
        engine_class=engine:GetClass():GetFullName()
    else
        engine=StaticFindObject(seed)
        assert(eligible(engine),'context_engine_missing_or_invalid')
        assert(engine:GetFullName():match('^%S+ (/.+)$')==seed and engine:GetClass():GetFullName()==engine_class,'context_engine_identity')
    end
    local viewport=get(engine,'GameViewport');if not valid(viewport) and not gi_key then return nil end
    local gi=get(viewport,'GameInstance');if not valid(gi) and not gi_key then return nil end
    local current=key(gi);assert(not gi_key or gi_key==current,'context_gameinstance_changed');gi_key=current
    local players,n=array(gi,'LocalPlayers',1);assert(n==1,'context_local_player_count')
    local lp=players[1];assert(eligible(lp) and same(get(lp,'ViewportClient'),viewport),'context_viewport_owner')
    local pc=get(lp,'PlayerController');if not valid(pc) and not house_key then return nil end
    assert(eligible(pc) and same(get(pc,'Player'),lp),'context_local_controller_owner')
    local w=pc:GetWorld();assert(eligible(w) and same(get(w,'OwningGameInstance'),gi),'context_world_owner')
    local name=w:GetFullName()
    local house=name:find('/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P.SpongeBobHouse_P',1,true)~=nil
    local menu=name:find('/Game/Maps/MainMenu/MainMenu_P.MainMenu_P',1,true)~=nil
    assert(house or (menu and not house_key),'context_unapproved_world_or_return')
    if house then
        local k=key(w);assert(not house_key or house_key==k,'context_house_replaced');house_key=k
    end
    return {engine=engine,viewport=viewport,gi=gi,lp=lp,pc=pc,world=w,house=house}
end
function M.players(c)
    local result={c.pc};local connections={};local driver=get(c.world,'NetDriver')
    if valid(driver) then
        assert(driver:GetClass():GetFName():ToString()=='SteamNetDriver','context_driver_class')
        assert(not valid(get(driver,'ServerConnection')),'context_not_listen_host')
        local a,n=array(driver,'ClientConnections',1)
        if c.house then local k=key(driver);assert(not driver_key or driver_key==k,'context_driver_replaced');driver_key=k end
        for i=1,n do
            local connection=a[i];assert(eligible(connection),'context_invalid_connection')
            assert(connection:GetClass():GetFName():ToString()=='SteamNetConnection','context_connection_class')
            local _,children=array(connection,'Children',0) -- missing reflection fails closed
            local pc=get(connection,'PlayerController')
            assert(eligible(pc) and not same(pc,c.pc),'context_missing_or_duplicate_remote_controller')
            assert(same(pc:GetWorld(),c.world) and same(get(pc,'Player'),connection),'context_remote_owner')
            result[#result+1]=pc;connections[#connections+1]=connection
        end
    elseif c.house then error('context_missing_listen_driver') end
    -- Full audits occur at the initial menu and House boundaries, never represented
    -- as a continuously complete inventory. No claim of an atomic global snapshot.
    local audit_key=c.house and 'house' or 'menu'
    if not audited[audit_key] then
        local engines=full('GameEngine');assert(#engines==1 and same(engines[1],c.engine),'context_audit_engine_mismatch')
        local gis=full('GameInstance');assert(#gis<=4,'context_audit_extra_gameinstances')
        local present=false
        for _,gi in ipairs(gis) do local _,n=array(gi,'LocalPlayers',1);present=present or same(gi,c.gi) end
        assert(present,'context_audit_missing_gameinstance')
        local inventory={};local raw={}
        for _,pc in ipairs(full('PlayerController')) do
            raw[#raw+1]=key(pc)
            if same(pc:GetWorld(),c.world) then
                local k=key(pc);assert(not inventory[k],'context_audit_duplicate_controller');inventory[k]=true
            end
        end
        print('[HostContext] full_boundary_inventory='..audit_key..' controllers='..table.concat(raw,'|')..'\n')
        for _,pc in ipairs(result) do local k=key(pc);assert(inventory[k],'context_audit_missing_controller');inventory[k]=nil end
        assert(next(inventory)==nil,'context_audit_detached_controller')
        -- Recheck graph after audit; no engine calls which intentionally mutate it.
        local local_array,local_count=array(c.gi,'LocalPlayers',1)
        assert(local_count==1 and same(local_array[1],c.lp) and same(get(c.viewport,'GameInstance'),c.gi)
            and same(get(c.lp,'PlayerController'),c.pc) and same(c.pc:GetWorld(),c.world),
            'context_audit_lifecycle_change')
        if valid(driver) then
            local current,current_count=array(driver,'ClientConnections',1)
            assert(current_count==#connections and same(get(c.world,'NetDriver'),driver),'context_audit_connection_change')
            for i,connection in ipairs(connections) do
                assert(same(current[i],connection) and same(get(connection,'PlayerController'),result[i+1])
                    and same(get(result[i+1],'Player'),connection),'context_audit_remote_change')
            end
        end
        print('[HostContext] boundary_audit='..audit_key..' controllers='..table.concat(raw,'|')..'\n')
        audited[audit_key]=true
    end
    return result,connections
end
return M
