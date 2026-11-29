-- Proven M1a query/canary technique, with an explicit portable expected path.
return function()
    local root='Mods/JoinStoryClient/'
    local f=assert(io.open(root..'expected-save-path.txt','rb'));local expected=f:read('*a');f:close()
    local function norm(s) return s:gsub('\\','/'):gsub('/+$',''):lower() end
    local query=assert(StaticFindObject('/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory'))
    local library=assert(StaticFindObject('/Script/Engine.Default__KismetSystemLibrary'))
    local prop=query:Reflection():GetProperty('ReturnValue')
    assert(prop:GetFullName():match('^StrProperty ') and prop:GetOffset_Internal()==0,'path_signature')
    local captured
    local a,b=RegisterHook('/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory',function() end,
        function(_,v) captured=v:get():ToString() end)
    local ok,err=pcall(function() query(library) end)
    UnregisterHook('/Script/Engine.KismetSystemLibrary:GetProjectSavedDirectory',a,b)
    assert(ok,err);assert(type(captured)=='string' and norm(captured)==norm(expected),'save_root_mismatch')
    local exists=assert(StaticFindObject('/Script/Engine.GameplayStatics:DoesSaveGameExist'))
    local statics=assert(StaticFindObject('/Script/Engine.Default__GameplayStatics'))
    for name,spec in pairs({SlotName={'StrProperty',0},UserIndex={'IntProperty',16},ReturnValue={'BoolProperty',20}}) do
        local p=exists:Reflection():GetProperty(name)
        assert(p:GetFullName():match('^'..spec[1]..' ') and p:GetOffset_Internal()==spec[2],'canary_signature_'..name)
    end
    assert(exists(statics,'M1aPathProbe_6c2a9d57',0)==true,'canary_positive')
    assert(exists(statics,'M1aPathProbe_6c2a9d57_Missing',0)==false,'canary_negative')
    print('[StoryCoop] SAVE_GUARD_OK\n')
end
