// Read-only exact-build input-stack observation. Included after the owning module's
// read() helper. Called only behind its existing native owner-thread gate.
// No engine function calls, hook changes, weak-serial allocation or retained objects.
#pragma once
#include <string.h>
#include <share.h>
static bool ui_input_failure(const wchar_t* module_log,const char* stage,uint64_t sequence,int crt_error,DWORD win_error) {
    // Preserve the FIRST failure separately from the possibly unavailable log sink.
    // Do not retry the sample or convert a failed observation into a passing gate.
    wchar_t path[MAX_PATH];wcscpy_s(path,module_log);auto slash=wcsrchr(path,L'\\');if(!slash)return false;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"ui-input-failure.json");
    char row[512];int n=sprintf_s(row,"{\"stage\":\"%s\",\"sequence\":%llu,\"thread\":%lu,\"tick_ms\":%llu,\"crt_error\":%d,\"win_error_context\":%lu,\"historical_cause_proven\":false}\n",
        stage,sequence,GetCurrentThreadId(),GetTickCount64(),crt_error,win_error);
    HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(h!=INVALID_HANDLE_VALUE){DWORD written=0;WriteFile(h,row,(DWORD)n,&written,nullptr);CloseHandle(h);}
    return false;
}
struct UiWeak { int index; int serial; };
struct UiArray { uintptr_t data; int count; int capacity; };
static_assert(sizeof(UiWeak)==8 && sizeof(UiArray)==16,"Pinned x64 layout");
static bool ui_request(const char* text,size_t n,uint64_t (&v)[3]) {
    size_t p=0;
    for(unsigned i=0;i<3;++i){
        size_t start=p;unsigned radix=i?16:10;v[i]=0;
        while(p<n && text[p]!=' ' && text[p]!='\n'){
            char c=text[p++];unsigned d=c>='0'&&c<='9'?unsigned(c-'0'):
                c>='A'&&c<='F'?unsigned(c-'A'+10):99;
            if(d>=radix || v[i]>(uint64_t(INT64_MAX)-d)/radix)return false;
            v[i]=v[i]*radix+d;
        }
        if(start==p||!v[i])return false;
        if(i<2 && (p==n||text[p++]!=' '))return false;
    }
    if(p<n&&text[p]=='\n')++p;
    return p==n;
}

static bool ui_pine_controller(uintptr_t image_base,uintptr_t pc) {
    uintptr_t expected=0,actual=0,array=0,match=0;int depth=-1,count=-1;
    return pc && read(image_base+0x32cafd0,expected) && expected && read(pc+0x10,actual) && actual
        && read(expected+0x38,depth) && depth>=0 && depth<128
        && read(actual+0x38,count) && count>=depth && read(actual+0x30,array) && array
        && read(array+8*depth,match) && match==expected+0x30;
}
static bool ui_weak_identity(uintptr_t image_base,uintptr_t object,UiWeak& weak) {
    uintptr_t chunks=0,chunk=0,live=0;int total=0;
    if(!object || !read(object+0xc,weak.index) || weak.index<0
      || !read(image_base+0x331f7a8+0x24,total) || total<=weak.index || total>16000000
      || !read(image_base+0x331f7a8+0x10,chunks) || !chunks
      || !read(chunks+8*(weak.index/65536),chunk) || !chunk)return false;
    uintptr_t item=chunk+24*(weak.index%65536);
    return read(item,live) && live==object && read(item+0x10,weak.serial) && weak.serial>=0;
}
static bool ui_stack_read(uintptr_t image_base,uintptr_t pc,uintptr_t expected_menu,
                          UiArray& array,UiWeak& weak,unsigned& matches) {
    uintptr_t menu=0,a=0,b=0;
    // Fixed class vtable pins distinguish this layout from an unrelated game build.
    if(!read(image_base+0x2631d50+0xbb0,a)||a!=image_base+0x1ad1170
      ||!read(image_base+0x2631d50+0xbb8,b)||b!=image_base+0x1acfc50
      ||!ui_pine_controller(image_base,pc)||!read(pc+0x5d8,menu)||!menu||menu!=expected_menu
      ||!ui_weak_identity(image_base,menu,weak)||!read(pc+0x4e0,array)
      ||array.count<0||array.capacity<array.count||array.capacity>256
      ||array.count>64||(array.count&&!array.data))return false;
    matches=0;
    for(int i=0;i<array.count;++i){
        UiWeak entry={};if(!read(array.data+8*i,entry))return false;
        if(weak.serial>0 && entry.index==weak.index && entry.serial==weak.serial)++matches;
    }
    UiArray after={};
    return read(pc+0x4e0,after) && after.data==array.data && after.count==array.count
        && after.capacity==array.capacity;
}
static bool ui_input_sample(const wchar_t* module_log) {
    wchar_t path[MAX_PATH];wcscpy_s(path,module_log);auto slash=wcsrchr(path,L'\\');if(!slash)return false;
    wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"ui-input-sample.txt");
    FILE* f=nullptr;int open_error=_wfopen_s(&f,path,L"rb");
    if(open_error||!f)return ui_input_failure(module_log,"request_open",0,open_error,GetLastError());
    char buf[160]={};size_t n=fread(buf,1,sizeof(buf)-1,f);bool large=!feof(f);fclose(f);
    uint64_t v[3]={};if(large||!ui_request(buf,n,v))return ui_input_failure(module_log,"request_parse",0,0,0);
    const auto seq=v[0],pc=v[1],menu=v[2];
    UiArray arr={};UiWeak weak={};unsigned matches=0;
    bool ok=ui_stack_read((uintptr_t)GetModuleHandleW(nullptr),(uintptr_t)pc,(uintptr_t)menu,arr,weak,matches);
    // This owner-thread diagnostic sink is also read by the supervisor. The secure
    // CRT default denies a compatible reader; explicitly permit shared access.
    // No retry or error suppression: exclusive locks and write failures still fail.
    f=_wfsopen(module_log,L"ab",_SH_DENYNO);open_error=f?0:errno;if(!open_error&&f){
        int written=fprintf(f,"{\"evidence\":\"RUNTIME_UI_INPUT_STACK\",\"event\":\"ui_input_stack\",\"sequence\":%llu,\"thread\":%lu,\"pc\":\"%llX\",\"menu\":\"%llX\",\"layout_valid\":%s,\"stack_count\":%d,\"menu_index\":%d,\"menu_serial\":%d,\"menu_matches\":%u,\"scope\":\"registered_component_stack_not_dispatch_or_slate_focus\"}\n",
          seq,GetCurrentThreadId(),pc,menu,ok?"true":"false",arr.count,weak.index,weak.serial,matches);
        int closed=fclose(f);
        if(written<0||closed)return ui_input_failure(module_log,"log_write_close",seq,errno,GetLastError());
        return ok?true:ui_input_failure(module_log,"layout",seq,0,0);
    }
    return ui_input_failure(module_log,"log_open",seq,open_error,GetLastError());
}
