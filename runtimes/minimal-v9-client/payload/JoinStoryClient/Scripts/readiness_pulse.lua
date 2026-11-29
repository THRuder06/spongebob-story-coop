-- No UObject storage: only primitive state/counters survive a synchronous pass.
return function(user,settings,pass,world,endpoint)
 local settings_initialized=false
 local counts={pulses=0,startup=0,shared=0,mutation=0}
 local active=false
 local function snapshot(fn)
  assert(not active,'nested readiness snapshot');active=true
  local ok,err=pcall(pass,fn);active=false
  if not ok then error(err) end
 end
 local function initialize()
  assert(not active,'initialization inside snapshot');user.initialize()
 end
 local function settings_outside()
  assert(not active,'settings inside snapshot');return settings()
 end
 local function pulse(menu_prepare)
  counts.pulses=counts.pulses+1
  if not settings_initialized then
   -- Preserve the original startup order and its mutating settings lifecycle.
   if user.observe()=='initialize' then initialize() end
   settings_initialized=settings_outside()==true
   snapshot(function()world();endpoint();if menu_prepare then menu_prepare() end end)
   counts.startup=counts.startup+1;return
  end
  -- The established settings module's monotonic ready branch returns immediately.
  assert(settings_outside()==true,'settings_readiness_regressed')
  local need_init=false
  snapshot(function()
   need_init=user.observe()=='initialize'
   if need_init then return end
   world();endpoint();if menu_prepare then menu_prepare() end
  end)
  if need_init then
   -- The probing pass and all its cached references are gone before mutation.
   initialize()
   snapshot(function()world();endpoint();if menu_prepare then menu_prepare() end end)
   counts.mutation=counts.mutation+1
  else counts.shared=counts.shared+1 end
 end
 return pulse,function()
  return counts.pulses,counts.startup,counts.shared,counts.mutation
 end
end
