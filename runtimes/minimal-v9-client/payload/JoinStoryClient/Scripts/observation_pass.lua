-- Exact-key discovery reuse for ONE synchronous, read-only GameThread pass.
-- No cache survives return/error; no inventory filtering or world/ownership cache.
return function(enabled, emit)
 local running=false
 return function(fn)
  assert(not running,'nested observation pass');running=true
  local find,static=FindAllOf,StaticFindObject
  local lists,objects={},{}
  local nq,ns,hq,hs,keys,items=0,0,0,0,0,0
  local fatal
  local function require_ok(ok,message)
   if not ok then fatal=message;error(message) end
  end
  local function copy(t)
   if t==nil then return nil end
   require_ok(type(t)=='table','enumeration result is not a table')
   local out,n={},0
   for k,v in pairs(t) do
    n=n+1;require_ok(n<=65536,'enumeration bound');require_ok(type(k)=='number' and k%1==0 and k>=1 and k<=#t,'non-dense enumeration')
    out[k]=v
   end
   require_ok(n==#t and n<=65536,'enumeration bound or hole');return out,n
  end
  FindAllOf=function(key,...)
   require_ok(type(key)=='string' and select('#',...)==0,'unsupported enumeration arguments')
   nq=nq+1
   local entry=lists[key]
   if enabled and entry then hq=hq+1;local out=copy(entry.value);return out end
   local value=find(key);local snapshot,n=copy(value)
   if not entry then keys=keys+1;require_ok(keys<=128,'discovery key bound') end
   items=items+(n or 0);require_ok(items<=262144,'pass inventory bound')
   if enabled then lists[key]={value=snapshot} end
   return value
  end
  StaticFindObject=function(key,...)
   require_ok(type(key)=='string' and select('#',...)==0,'unsupported static arguments')
   ns=ns+1;local value=objects[key]
   if enabled and value~=nil then
    require_ok(value:IsValid(),'cached static object invalidated within pass')
    hs=hs+1;return value
   end
   value=static(key)
   -- Missing/invalid objects are never cached; preserve repeated optional queries.
   if enabled and value~=nil and value:IsValid() then
    keys=keys+1;require_ok(keys<=128,'discovery key bound');objects[key]=value
   end
   return value
  end
  local ok,err=pcall(fn)
  FindAllOf,StaticFindObject=find,static
  lists,objects=nil,nil;running=false
  emit(nq,ns,hq,hs,items)
  if fatal then error(fatal) end
  if not ok then error(err) end
 end
end
