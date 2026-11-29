// First failure only. Evidence is separate from the possibly locked main log.
#pragma once
#include <errno.h>
static volatile LONG ui_failure_claimed=0;
static void ui_clear_errors(){errno=0;_set_doserrno(0);SetLastError(ERROR_SUCCESS);}
struct UiErrors {int crt;DWORD win;unsigned long dos;};
static UiErrors ui_errors(){UiErrors e={errno,GetLastError(),0};_get_doserrno(&e.dos);return e;}
static bool ui_fail(const wchar_t* module_log,const char* stage,const char* operation,UiErrors e,uint64_t sequence=0){
 if(InterlockedCompareExchange(&ui_failure_claimed,1,0)!=0)return false;
 wchar_t path[MAX_PATH];wcscpy_s(path,module_log);auto slash=wcsrchr(path,L'\\');
 if(!slash){OutputDebugStringA("StoryCoop UI first-failure path unavailable");return false;}
 wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"ui-first-failure.private.json");
 FILETIME t;GetSystemTimeAsFileTime(&t);ULARGE_INTEGER u;u.LowPart=t.dwLowDateTime;u.HighPart=t.dwHighDateTime;
 char buffer[1024];int n=sprintf_s(buffer,
 "{\"schema\":\"ui-first-failure-v1\",\"pid\":%lu,\"thread\":%lu,\"utc_ms\":%llu,\"stage\":\"%s\",\"operation\":\"%s\",\"errno\":%d,\"win32_error\":%lu,\"doserrno\":%lu,\"sequence\":%llu,\"scope\":\"first_observed_failure_not_causal_process_attribution\"}\n",
 GetCurrentProcessId(),GetCurrentThreadId(),(u.QuadPart-116444736000000000ULL)/10000,stage,operation,e.crt,e.win,e.dos,sequence);
 HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 DWORD written=0;bool ok=h!=INVALID_HANDLE_VALUE&&n>0&&WriteFile(h,buffer,(DWORD)n,&written,nullptr)&&written==(DWORD)n;
 if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);
 if(!ok){OutputDebugStringA("StoryCoop UI first-failure persistence failed");
  wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"ui-first-failure-io-error.txt");
  h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
  if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);
 }
 return false;
}
