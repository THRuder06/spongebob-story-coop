// QPC cadence of the EXISTING online subsystem Tick wrapper; not GPU frame times.
// Bounded in-memory one-second aggregates; no hot-path allocation or file I/O.
#pragma once
#include "profile_detail.h"
struct TickWindow {int64_t start,end,max_gap,sum_gap;unsigned ticks,over100,over250,over500;};
static TickWindow tick_windows[4096],tick_current={};
static unsigned tick_window_count=0;static int64_t tick_previous=0,tick_frequency=0;
static DWORD tick_owner=0;static bool tick_failed=false,tick_finished=false;
static void tick_observe(){
 if(tick_finished)return;
 const DWORD thread=GetCurrentThreadId();
 if(!tick_owner){tick_owner=thread;LARGE_INTEGER f;QueryPerformanceFrequency(&f);tick_frequency=f.QuadPart;}
 if(thread!=tick_owner){tick_failed=true;return;}
 LARGE_INTEGER now;QueryPerformanceCounter(&now);const int64_t q=now.QuadPart;detail_tick(q,thread);
 if(!tick_current.start)tick_current.start=q;
 if(tick_previous){const auto gap=q-tick_previous;
  if(gap<0){tick_failed=true;return;}
  tick_current.sum_gap+=gap;if(gap>tick_current.max_gap)tick_current.max_gap=gap;
  tick_current.over100+=gap>tick_frequency/10;tick_current.over250+=gap>tick_frequency/4;tick_current.over500+=gap>tick_frequency/2;
 }
 tick_current.end=q;++tick_current.ticks;tick_previous=q;
 if(q-tick_current.start>=tick_frequency){
  if(tick_window_count==4096){tick_failed=true;return;}
  tick_windows[tick_window_count++]=tick_current;tick_current={};
 }
}
static void tick_finish(const wchar_t* module_log){
 if(tick_finished)return;tick_finished=true;detail_finish(module_log);
 if(tick_owner && GetCurrentThreadId()!=tick_owner)tick_failed=true;
 if(tick_current.ticks){if(tick_window_count<4096)tick_windows[tick_window_count++]=tick_current;else tick_failed=true;}
 wchar_t path[MAX_PATH];wcscpy_s(path,module_log);auto slash=wcsrchr(path,L'\\');if(!slash)return;
 wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"tick-gaps.jsonl");
 HANDLE f=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 char b[512];DWORD wrote=0;int n=sprintf_s(b,"{\"schema\":\"native-tick-gap-v1\",\"pid\":%lu,\"thread\":%lu,\"frequency\":%lld,\"count\":%u,\"failed\":%s,\"scope\":\"online_tick_cadence_not_presented_frames\"}\n",GetCurrentProcessId(),tick_owner,tick_frequency,tick_window_count,tick_failed?"true":"false");
 bool ok=f!=INVALID_HANDLE_VALUE&&n>0&&WriteFile(f,b,(DWORD)n,&wrote,nullptr)&&wrote==(DWORD)n;
 if(ok)for(unsigned i=0;i<tick_window_count;++i){auto&r=tick_windows[i];
  n=sprintf_s(b,"{\"start\":%lld,\"end\":%lld,\"max_gap\":%lld,\"sum_gap\":%lld,\"ticks\":%u,\"over100ms\":%u,\"over250ms\":%u,\"over500ms\":%u}\n",r.start,r.end,r.max_gap,r.sum_gap,r.ticks,r.over100,r.over250,r.over500);
  if(n<0||!WriteFile(f,b,(DWORD)n,&wrote,nullptr)||wrote!=(DWORD)n){ok=false;break;}
 }
 if(f!=INVALID_HANDLE_VALUE)CloseHandle(f);
 if(!ok){wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"tick-gaps-io-error.txt");
  f=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);if(f!=INVALID_HANDLE_VALUE)CloseHandle(f);
 }
}
