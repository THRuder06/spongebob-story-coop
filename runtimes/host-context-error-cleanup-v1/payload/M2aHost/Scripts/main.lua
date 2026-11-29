-- M1aObserver revision 4: UE4SS v3.0.1, commit d935b5b23bac03b65c14ae38382b02007204cc2e.
-- Approved guarded main-menu inspection. No gameplay/session mutations.
-- One reflected BlueprintPure path query with a temporary read-only return hook.

local PREFIX = "[M2aObserver]"
local INTERVAL_MS = 1000
local MAX_SAMPLES = 110
local MAX_PENDING_TICKS = 10
local MAIN_MENU = "/Game/Maps/MainMenu/MainMenu_P.MainMenu_P"
local stopped, pending, samples, pending_ticks = false, false, 0, 0
local last = {}
local metadata_done = false

local function token(value)
    return tostring(value):gsub("[^%w%./_:%-]", "_"):sub(1, 320)
end

local function log(scope, key, status, value)
    if value == nil then value = "unknown" end
    local record = "scope=" .. token(scope) .. " key=" .. token(key)
        .. " status=" .. token(status) .. " value=" .. token(value)
    local identity = scope .. "/" .. key
    if last[identity] ~= record then
        print(PREFIX .. " sample=" .. samples .. " " .. record .. "\n")
        last[identity] = record
    end
end

local function stop(reason)
    if not stopped then
        stopped = true
        log("observer", "stop", "FAIL", reason)
    end
end

local function valid(obj)
    if obj == nil then return false end
    local ok, result = pcall(function() return obj:IsValid() end)
    return ok and result == true
end

local function name(obj)
    if not valid(obj) then return "unknown:null_or_invalid" end
    local ok, result = pcall(function() return obj:GetFullName() end)
    return ok and type(result) == "string" and result or "unknown:name_read_error"
end

local function same(a, b)
    if not valid(a) or not valid(b) then return false end
    local ok, result = pcall(function() return a:GetAddress() == b:GetAddress() end)
    return ok and result == true
end

local function read(obj, key)
    if not valid(obj) then return nil, "unknown:owner_null_or_invalid" end
    local ok, value = pcall(function() return obj:GetPropertyValue(key) end)
    if not ok then return nil, "unknown:property_read_error" end
    if value == nil then return nil, "unknown:property_absent_or_nil" end
    return value, "read"
end

local function object_property(scope, obj, key)
    local value, status = read(obj, key)
    if not valid(value) then
        log(scope, key, status == "read" and "null_or_invalid" or status, "unknown")
        return nil
    end
    log(scope, key, "referenced", name(value))
    return value
end

local function count_array(scope, obj, key)
    local array, status = read(obj, key)
    if not array then
        log(scope, key .. ".count", status, "unknown")
        return nil, nil
    end
    local ok, count = pcall(function() return array:GetArrayNum() end)
    if not ok or type(count) ~= "number" or count < 0 or count % 1 ~= 0 then
        log(scope, key .. ".count", "unknown:array_count_read_error", "unknown")
        return nil, nil
    end
    log(scope, key .. ".count", "observed", count)
    return count, array
end

local function instances(class_name, limit)
    local ok, objects = pcall(function() return FindAllOf(class_name) end)
    if not ok then
        log("global:" .. class_name, "enumeration", "unknown:find_error", "unknown")
        return nil
    end
    local result = {}
    for _, obj in pairs(objects or {}) do
        if valid(obj) then
            local checked, reject = pcall(function()
                return obj:IsAnyClass() or obj:HasAnyFlags(0x30) -- CDO or archetype
            end)
            if not checked then
                stop("object_flag_validation_failed")
                return nil
            end
            if not reject then result[#result + 1] = obj end
        end
    end
    log("global:" .. class_name, "candidate_count", "observed", #result)
    if #result > limit then
        log("global:" .. class_name, "candidate_list", "truncated", limit)
    end
    return result
end

local function candidate_census(active_gi, active_world)
    local classes = {
        "PINE_OnlineSubsystem", "PINE_OnlineSessionClient", "PINE_GameSession",
        "GameSession", "SteamNetDriver", "IpNetDriver", "NetDriver"
    }
    for _, class_name in ipairs(classes) do
        local objects = instances(class_name, 4)
        for index, obj in ipairs(objects or {}) do
            if index > 4 then break end
            local scope = "candidate:" .. class_name .. ":" .. index
            log(scope, "object", "global_candidate_only", name(obj))
            local ok, outer = pcall(function() return obj:GetOuter() end)
            log(scope, "outer", ok and "read" or "unknown:outer_read_error", name(outer))
            -- Ownership context is evidence, not proof that a session/driver is active.
            log(scope, "direct_outer_is_active_gi", "comparison", same(outer, active_gi))
            log(scope, "direct_outer_is_active_world", "comparison", same(outer, active_world))
        end
    end
end

local function metadata_and_path()
    -- UE4.23 uses UObject-based UProperties. Never load assets to enumerate them.
    -- Return values do not stop ForEachUObject in the pinned implementation.
    local targets = {
        ".PINE_OnlineSubsystem", ".PINE_OnlineSessionClient", ".PINE_GameSession",
        ".PINE_GameInstance", ".PINE_SaveManager", ".PineappleGameMode",
        ".PINE_MP_GameMode", ".PINE_PlayerController", ".PINE_MP_PlayerController",
        "BP_PINE_GameInstance_C", "UMG_MainMenu_C", "BP_MainMenuGameMode_C",
        ".KismetSystemLibrary:GetProjectSavedDirectory", ".GameplayStatics:DoesSaveGameExist"
    }
    local seen, matched = 0, 0
    local saved_properties = {}
    ForEachUObject(function(obj)
        seen = seen + 1
        if seen > 150000 or matched >= 2000 or not valid(obj) then return end
        local full = name(obj)
        if not (full:match("^Function ") or full:match("^%w*Property ") or full:match("^Class ")) then return end
        local selected = false
        for _, fragment in ipairs(targets) do
            if full:find(fragment, 1, true) then selected = true; break end
        end
        if not selected then return end
        matched = matched + 1
        local flags = "not_function"
        if full:match("^Function ") then
            local ok, value = pcall(function() return obj:GetFunctionFlags() end)
            flags = ok and string.format("0x%08X", value) or "unknown"
        end
        print(PREFIX .. " METADATA " .. full .. " flags=" .. flags .. "\n")
        if full:find(".KismetSystemLibrary:GetProjectSavedDirectory.", 1, true) then
            saved_properties[#saved_properties + 1] = full
        end
    end)
    log("metadata", "enumeration", seen <= 150000 and matched < 2000 and "complete" or "truncated", seen .. ":" .. matched)
    local query = StaticFindObject("/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory")
    local library = StaticFindObject("/Script/Engine.Default__KismetSystemLibrary")
    if valid(query) and valid(library) and #saved_properties == 1
        and saved_properties[1]:match("^StrProperty ") and saved_properties[1]:match("%.ReturnValue$") then
        local flags = query:GetFunctionFlags()
        if (flags & 0x10000000) ~= 0 and (flags & 0x2000) ~= 0 then
            -- v3.0.1's FString return wrapper references a temporary argument buffer.
            -- Read its contents inside the post hook, before that buffer is destroyed.
            local captured, capture_error
            local function post(_, result)
                local ok, value = pcall(function() return result:get():ToString() end)
                if ok then captured = value else capture_error = tostring(value) end
                -- No return override: returning nil preserves the original result.
            end
            local pre_id, post_id = RegisterHook("/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory", function() end, post)
            local ok, reason = pcall(function() query(library) end) -- Discard unsafe wrapper.
            UnregisterHook("/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory", pre_id, post_id)
            if not ok then error(reason) end
            if capture_error then error(capture_error) end
            local normalized = type(captured) == "string" and captured:gsub("\\", "/") or ""
            local expected_file=assert(io.open("Mods/StoryEndpoint/expected-save-path.txt","rb"));local expected_path=expected_file:read("*a");expected_file:close()
            if normalized:gsub("/+$", ""):lower() ~= expected_path:gsub("\\", "/"):gsub("/+$", ""):lower() then
                print(PREFIX .. " PATH_QUERY_REJECTED=" .. tostring(captured) .. "\n")
                error("effective_saved_path_not_expected_workspace_directory")
            end
            print(PREFIX .. " EFFECTIVE_PROJECT_SAVED_DIRECTORY=" .. normalized .. "\n")
            log("paths", "ProjectSavedDirectory", "verified_workspace_path", "runtime-user/Saved")
            -- The launcher owns/removes a non-save marker in the workspace SaveGames folder.
            -- This native query only checks existence; never deserialize or save the marker.
            local exists = StaticFindObject("/Script/Engine.GameplayStatics:DoesSaveGameExist")
            local statics = StaticFindObject("/Script/Engine.Default__GameplayStatics")
            if not valid(exists) or not valid(statics) then error("save_existence_query_missing") end
            local expected = {SlotName="StrProperty", UserIndex="IntProperty", ReturnValue="BoolProperty"}
            local offsets = {}
            for key, kind in pairs(expected) do
                local prop = exists:Reflection():GetProperty(key)
                local full = prop:GetFullName()
                if type(full) ~= "string" or not full:match("^" .. kind .. " ") then error("save_existence_signature_mismatch") end
                offsets[key] = prop:GetOffset_Internal()
                log("save_query_signature", key, "offset", offsets[key])
            end
            if not (offsets.SlotName < offsets.UserIndex and offsets.UserIndex < offsets.ReturnValue) then
                error("save_existence_argument_order_not_verified")
            end
            local positive = exists(statics, "M1aPathProbe_6c2a9d57", 0)
            local negative = exists(statics, "M1aPathProbe_6c2a9d57_Missing", 0)
            print(PREFIX .. " SAVE_PATH_CANARY positive=" .. tostring(positive) .. " negative=" .. tostring(negative) .. "\n")
            if positive ~= true or negative ~= false then error("save_path_canary_failed") end
            log("paths", "SaveGameExistence", "verified_workspace_canary", "positive_true_negative_false")
        else log("paths", "ProjectSavedDirectory", "unknown:query_flags_not_expected", flags) end
    else log("paths", "ProjectSavedDirectory", "unknown:query_signature_not_verified", #saved_properties) end
end

-- M2a extension inserted into a separate copy of the passing observer.
local STORY='/Game/Maps/BikiniBottom/SpongeBobHouse/SpongeBobHouse_P'
local host_started, travel_seen, host_failed, restored=false,false,false,false
local original_lobby, story_samples=nil,0
local function trace(s) print('[M2aHost] '..s..'\n') end
local function check_function(path, fields)
    local f=StaticFindObject(path);assert(valid(f),'missing function '..path)
    for key,spec in pairs(fields) do
        local p=f:Reflection():GetProperty(key)
        assert(p:GetFullName():match('^'..spec[1]..' ') and p:GetOffset_Internal()==spec[2],'signature mismatch '..key)
    end
    return f
end
local settings_requested=false
local settings_user_requested=false
local settings_wait=0
local function settings_ready(gi,lp)
    settings_wait=settings_wait+1
    assert(settings_wait<35,'settings_initialization_timeout')
    local user=gi:GetPropertyValue('UserHandler')
    if not valid(user) then return false end
    if not user:HasUser() then
        if not settings_user_requested then
            settings_user_requested=true
            trace('SETTINGS_USER_REQUEST')
            user:UpdateCurrentUser()
        end
        return false
    end
    if not settings_requested then
        settings_requested=true
        local base='/Game/Blueprints/GameInstance/BP_PINE_GameInstance.BP_PINE_GameInstance_C:'
        for _,key in ipairs({'LoadUserSettings','InitDefaultSettings','InitUserSettings','SaveUserSettings','SetupConfigManager'}) do
            assert(valid(StaticFindObject(base..key)),'missing settings function '..key)
            RegisterHook(base..key,function(ctx)
                local g=ctx:get()
                if key=='SaveUserSettings' then SettingsQASaveCount=(SettingsQASaveCount or 0)+1 end
                trace('SETTINGS_SCRIPT_OBSERVED '..key..' loaded='..tostring(g:GetPropertyValue('HasLoadedUserSettings'))..' options='..name(g:GetPropertyValue('SaveOptions')))
            end,function(ctx)
                local g=ctx:get()
                trace('SETTINGS_RETURN '..key..' loaded='..tostring(g:GetPropertyValue('HasLoadedUserSettings'))..' options='..name(g:GetPropertyValue('SaveOptions')))
            end)
        end
        if not gi:GetPropertyValue('HasLoadedUserSettings') then
            -- Cooked MainMenu_P.DoShowMainMenu has no parameters. The normal PC
            -- path calls it after UpdateCurrentUser; it loads settings and then
            -- performs latent SetupConfigManager/ShowMenu on the next frame.
            local menus={}
            for _,m in ipairs(FindAllOf('MainMenu_P_C') or {}) do
                if valid(m) and not m:HasAnyFlags(0x30) and same(m:GetWorld(),lp:GetPropertyValue('PlayerController'):GetWorld()) then menus[#menus+1]=m end
            end
            assert(#menus==1,'settings_requires_unique_active_mainmenu')
            local show=check_function('/Game/Maps/MainMenu/MainMenu_P.MainMenu_P_C:DoShowMainMenu',{})
            trace('SETTINGS_NORMAL_MENU_REQUEST default_options='..name(gi:GetPropertyValue('DefaultOptions')))
            show(menus[1])
        end
        return false -- Let the original zero-delay setup finish; never host in this frame.
    end
    local options=gi:GetPropertyValue('SaveOptions')
    if not gi:GetPropertyValue('HasLoadedUserSettings') or not valid(options) then return false end
    assert(options:GetClass():GetFName():ToString()=='SaveOptions_C','unexpected_settings_class')
    trace('SETTINGS_READY options='..name(options))
    return true
end
local function begin_host(gi,lp)
    assert(not host_started)
    local fresh=assert(_G.StoryHostContext.root(),'host_action_context_missing')
    _G.StoryHostContext.players(fresh) -- boundary audit before the native host action
    assert(same(fresh.gi,gi) and same(fresh.lp,lp),'host_action_context_changed')
    local marker=assert(io.open('Mods/M2aHost/enable-host-once.txt','r'),'explicit test opt-in missing')
    local intent=marker:read('*a');marker:close();assert(intent=='PRIVATE_STORY_TEST\n')
    local base='/Game/UI/Menus/UMG_MainMenuOptions.UMG_MainMenuOptions_C:'
    local query=check_function('/Script/UMG.Widget:GetOwningLocalPlayer',{ReturnValue={'ObjectProperty',0}})
    local owners={}
    for _,o in ipairs(FindAllOf('UMG_MainMenuOptions_C') or {}) do
        if valid(o) and not o:HasAnyFlags(0x30) and same(query(o),lp) then owners[#owners+1]=o end
    end
    assert(#owners==1,'active menu widget not unique')
    local apply=check_function(base..'ApplySessionOption',{OptionID={'NameProperty',0},OptionIndex={'IntProperty',8},OptionValue={'FloatProperty',12}})
    local host=check_function('/Script/Pineapple.PINE_OnlineSubsystem:HostSession',{
        LocalPlayer={'ObjectProperty',0},SessionType={'EnumProperty',8},OnFailureCallback={'DelegateProperty',12},ReturnValue={'BoolProperty',28}})
    assert(host:Reflection():GetProperty('SessionType'):GetEnum():GetNameByValue(1):ToString()=='EPINE_SessionType::Private')
    local lobby_prop=gi:Reflection():GetProperty('MultiplayerLobbyLevelName')
    assert(lobby_prop:GetFullName():match('^NameProperty ') and lobby_prop:GetOffset_Internal()==1464,'lobby property mismatch')
    check_function(base..'OnOnlineFailure',{OnlineError={'EnumProperty',0}})
    check_function('/Script/Engine.GameplayStatics:OpenLevel',{
        WorldContextObject={'ObjectProperty',0},LevelName={'NameProperty',8},bAbsolute={'BoolProperty',16},Options={'StrProperty',24}})
    RegisterHook(base..'OnOnlineFailure',function(_,err)
        host_failed=true;trace('FAILURE_CALLBACK error='..tostring(err:get()))
        stop('native_session_failure')
    end)
    -- Native completion calls OpenLevel directly in C++; its UFunction hook does not observe that call.
    original_lobby=gi:GetPropertyValue('MultiplayerLobbyLevelName'):ToString()
    gi:SetPropertyValue('MultiplayerLobbyLevelName',FName(STORY))
    assert(gi:GetPropertyValue('MultiplayerLobbyLevelName'):ToString()==STORY,'lobby redirect failed')
    trace('LOBBY_REDIRECT original='..original_lobby..' target='..STORY)
    host_started=true
    trace('CALL ApplySessionOption HostPrivateGame 0 0')
    apply(owners[1],FName('HostPrivateGame'),0,0.0)
    trace('WRAPPER_RETURNED SessionType='..tostring(owners[1]:GetPropertyValue('SessionType')))
end
local function host_observation(gi,lp,pc,world,gm,driver,count)
    if not host_started and metadata_done and samples>=8 and settings_ready(gi,lp) then begin_host(gi,lp) end
    if not valid(world) then return end
    if name(world):find(STORY..'.SpongeBobHouse_P',1,true) then
        story_samples=story_samples+1
        local options=gm:GetPropertyValue('OptionsString'):ToString()
        if not travel_seen then
            trace('CAMPAIGN_TRANSITION_OBSERVED options='..options)
            travel_seen=host_started and options:find('?listen',1,true)~=nil and options:find('?IsLocal=False',1,true)~=nil
        end
        local pawn=read(pc,'Pawn');local owner=read(pawn,'Controller')
        local server=read(driver,'ServerConnection')
        local mode=valid(gm) and gm:GetClass():GetFName():ToString() or 'null'
        local driver_class=valid(driver) and driver:GetClass():GetFName():ToString() or 'null'
        local owned=valid(pawn) and same(owner,pc) and same(read(pc,'Player'),lp)
        local sys=StaticFindObject('/Script/Engine.Default__KismetSystemLibrary')
        local values={}
        for _,q in ipairs({'IsServer','IsStandalone','IsDedicatedServer'}) do
            local f=check_function('/Script/Engine.KismetSystemLibrary:'..q,{WorldContextObject={'ObjectProperty',0},ReturnValue={'BoolProperty',8}})
            values[q]=f(sys,world)
        end
        trace('WORLD sample='..samples..' mode='..mode..' driver='..driver_class..' local_players='..tostring(count)
            ..' possessed='..tostring(owned)..' server_connection='..tostring(valid(server))
            ..' is_server='..tostring(values.IsServer)..' standalone='..tostring(values.IsStandalone)..' dedicated='..tostring(values.IsDedicatedServer))
        if not restored then
            gi:SetPropertyValue('MultiplayerLobbyLevelName',FName(original_lobby));restored=true
            trace('LOBBY_FIELD_RESTORED')
        end
        if travel_seen and not host_failed and count==1 and mode=='BP_PINE_GameMode_C' and driver_class=='SteamNetDriver'
            and owned and not valid(server) and values.IsServer==true and values.IsStandalone==false and values.IsDedicatedServer==false then
            trace('HOST_GATE_SAMPLE_PASS')
        end
    elseif host_started and samples>70 then stop('native_host_campaign_timeout') end
end

local function sample()
    if stopped then return end
    samples = samples + 1
    local c=assert(_G.StoryHostContext,'missing_host_context').root()
    if not c then return end
    -- Fresh current graph, not retained userdata or a complete steady GI census.
    local engine,viewport,viewport_gi=c.engine,c.viewport,c.gi
    local active_gi,local_player,active_count=c.gi,c.lp,1
    log("active", "GameInstance", active_gi and "viewport_association" or "unknown:association_unavailable", name(active_gi))
    log("active", "LocalPlayers.count", active_count ~= nil and "observed" or "unknown:not_readable", active_count)

    local pc = object_property("active_local_player", local_player, "PlayerController")
    local world
    if valid(pc) then
        -- The pinned implementation provides GetWorld on AActor, not generic UObject.
        local ok, result = pcall(function() return pc:GetWorld() end)
        if ok and valid(result) then world = result end
    end
    local owning_gi = object_property("controller_world", world, "OwningGameInstance")
    if not same(owning_gi, active_gi) then
        world = nil
        log("active", "World", "unknown:owning_gameinstance_not_verified", "unknown")
    else
        local world_name = name(world)
        log("active", "World", "controller_and_gameinstance_association", world_name)
        if not world_name:find(MAIN_MENU, 1, true) and not world_name:find(STORY..'.SpongeBobHouse_P',1,true) then
            stop("world_outside_approved_main_menu_scope")
            return -- No travel, teardown, or process manipulation is performed.
        end
    end

    object_property("active_controller", pc, "Pawn")
    object_property("active_controller", pc, "PlayerState")
    object_property("active_controller", pc, "PlayerCameraManager")
    local gm = object_property("active_world", world, "AuthorityGameMode")
    object_property("active_world", world, "GameState")
    local driver = object_property("active_world", world, "NetDriver")
    object_property("active_driver", driver, "ServerConnection")
    count_array("active_driver", driver, "ClientConnections")
    object_property("active_gamemode", gm, "GameSession")
    object_property("active_gameinstance", active_gi, "OnlineSession")
    object_property("active_gameinstance", active_gi, "OnlineSubsystem")
    local local_mp, mp_status = read(gm, "UseLocalMP")
    log("active_gamemode", "UseLocalMP", type(local_mp) == "boolean" and "observed"
        or (mp_status == "read" and "unknown:unsupported_property_type" or mp_status),
        type(local_mp) == "boolean" and tostring(local_mp) or "unknown")
    if samples == 1 then candidate_census(active_gi, world) end -- setup diagnostics only
    if samples >= 3 and active_count == 1 and valid(world) and not metadata_done then
        metadata_done = true
        local ok, reason = pcall(metadata_and_path)
        if not ok then
            print(PREFIX .. " METADATA_ERROR " .. tostring(reason) .. "\n")
            stop("metadata_or_path_query_failed")
        end
    end
    host_observation(active_gi,local_player,pc,world,gm,driver,active_count)
    if samples >= MAX_SAMPLES then
        stopped = true
        log("observer", "stop", "bounded_sampling_complete", "runtime_acceptance_still_required")
    end
end

-- Metadata checks do not access game UObjects. No observer call runs on the async thread.
if type(LoopAsync) ~= "function" or type(ExecuteInGameThread) ~= "function"
    or type(FindAllOf) ~= "function" then
    stop("required_ue4ss_api_unavailable")
    return
end
local version_ok, major, minor, patch = pcall(function() return UE4SS.GetVersion() end)
if not version_ok or major ~= 3 or minor ~= 0 or patch ~= 1 then
    stop("requires_ue4ss_3.0.1")
    return
end
print(PREFIX .. " staged_observer_started; opt_in_native_private_host_experiment; no_runtime_pass_claimed\n")
LoopAsync(INTERVAL_MS, function()
    if stopped then return true end
    if pending then
        pending_ticks = pending_ticks + 1
        if pending_ticks >= MAX_PENDING_TICKS then stop("game_thread_callback_timeout") end
        return stopped
    end
    pending, pending_ticks = true, 0
    local queued = pcall(function()
        ExecuteInGameThread(function()
            if not stopped then
                local ok,err = pcall(sample)
                if not ok then print("[M2aHost] ERROR "..tostring(err).."\n"); stop("uncaught_sample_lua_error") end
            end
            pending = false
        end)
    end)
    if not queued then
        pending = false
        stop("game_thread_queue_failed")
    end
    return stopped
end)
