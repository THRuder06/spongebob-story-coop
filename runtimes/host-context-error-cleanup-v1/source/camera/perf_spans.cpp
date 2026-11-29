// LOCAL diagnostic attribution only. No Unreal/Steam pointers, hooks or callbacks.
// QPC spans stay in bounded memory; one explicit shutdown flush outside measurements.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <wchar.h>
#include <share.h>
#include <io.h>
#include <fcntl.h>
static HMODULE module;
struct Span {unsigned id;DWORD thread;int64_t start,end;};
static Span rows[16384];static unsigned count=0;static bool failed=false,finished=false;
static int64_t starts[10];static DWORD threads[10];static bool active[10];
static SRWLOCK lock=SRWLOCK_INIT;
static int64_t now(){LARGE_INTEGER t;QueryPerformanceCounter(&t);return t.QuadPart;}
static void begin(unsigned id){AcquireSRWLockExclusive(&lock);if(!finished){if(active[id])failed=true;else{starts[id]=now();threads[id]=GetCurrentThreadId();active[id]=true;}}ReleaseSRWLockExclusive(&lock);}
static void end(unsigned id){const auto t=now();AcquireSRWLockExclusive(&lock);if(!finished){
 if(!active[id]||threads[id]!=GetCurrentThreadId()||count==16384)failed=true;
 else rows[count++]={id,threads[id],starts[id],t};active[id]=false;
 }ReleaseSRWLockExclusive(&lock);}
#define EXPORT_SPAN(name,id) extern "C" __declspec(dllexport) int begin_##name(void*){begin(id);return 0;} extern "C" __declspec(dllexport) int end_##name(void*){end(id);return 0;}
EXPORT_SPAN(serial,0)
EXPORT_SPAN(writer_flush,1)
EXPORT_SPAN(live_host,2)
EXPORT_SPAN(endpoint,3)
EXPORT_SPAN(ui,4)
EXPORT_SPAN(camera_state,5)
EXPORT_SPAN(state_probe,6)
EXPORT_SPAN(enumeration,7)
EXPORT_SPAN(static_lookup,8)
extern "C" __declspec(dllexport) int perf_finish(void*){
 AcquireSRWLockExclusive(&lock);if(finished){ReleaseSRWLockExclusive(&lock);return 0;}finished=true;
 for(unsigned i=0;i<10;++i)if(active[i])failed=true;
 wchar_t path[MAX_PATH];DWORD n=GetModuleFileNameW(module,path,MAX_PATH);auto slash=wcsrchr(path,L'\\');
 if(!n||n>=MAX_PATH||!slash){ReleaseSRWLockExclusive(&lock);return 0;}
 wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"perf-spans.jsonl");
 LARGE_INTEGER freq;QueryPerformanceFrequency(&freq);
 HANDLE file=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 int fd=file==INVALID_HANDLE_VALUE?-1:_open_osfhandle((intptr_t)file,_O_BINARY|_O_WRONLY);
 if(fd<0&&file!=INVALID_HANDLE_VALUE)CloseHandle(file);
 FILE* f=fd<0?nullptr:_fdopen(fd,"wb");if(fd>=0&&!f)_close(fd);
 if(f){bool ok=fprintf(f,"{\"schema\":\"local-qpc-spans-v1\",\"pid\":%lu,\"frequency\":%lld,\"count\":%u,\"failed\":%s,\"scope\":\"component_execution_not_presented_frames\"}\n",GetCurrentProcessId(),freq.QuadPart,count,failed?"true":"false")>=0;
  for(unsigned i=0;i<count;++i){auto&r=rows[i];if(fprintf(f,"{\"id\":%u,\"thread\":%lu,\"start\":%lld,\"end\":%lld}\n",r.id,r.thread,r.start,r.end)<0)ok=false;}
  if(fclose(f)!=0)ok=false;
  if(!ok){wcscat_s(path,L".error");HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);}
 }ReleaseSRWLockExclusive(&lock);return 0;
}
extern "C" __declspec(dllexport) int perf_stop_if_requested(void* context){
 wchar_t path[MAX_PATH];DWORD n=GetModuleFileNameW(module,path,MAX_PATH);auto slash=wcsrchr(path,L'\\');
 if(!n||n>=MAX_PATH||!slash)return 0;
 wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"camera-stop.txt");
 if(GetFileAttributesW(path)!=INVALID_FILE_ATTRIBUTES)perf_finish(context);return 0;
}
BOOL WINAPI DllMain(HINSTANCE h,DWORD reason,LPVOID){if(reason==DLL_PROCESS_ATTACH){module=h;DisableThreadLibraryCalls(h);}return TRUE;}
