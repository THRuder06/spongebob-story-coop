// Read-only QPC evidence on the EXISTING verified owner thread; no new hooks.
// Memory bounded, no hot-path allocation/locks/I/O. Three writes at normal finish.
#pragma once
struct DetailSpan {int64_t start,end;unsigned tag;DWORD thread;};
struct DetailHeader {char magic[8];DWORD pid,owner;int64_t frequency;unsigned ticks,spans,failed,reserved;};
static_assert(sizeof(DetailHeader)==40 && sizeof(DetailSpan)==24,"Pinned evidence format");
static int64_t detail_ticks[65536],detail_start[128];
static bool detail_active[128];static DetailSpan detail_spans[32768];
static unsigned detail_tick_count=0,detail_span_count=0;
static DWORD detail_owner=0;static bool detail_failed=false,detail_finished=false;
static int64_t detail_now(){LARGE_INTEGER q;QueryPerformanceCounter(&q);return q.QuadPart;}
static void detail_tick(int64_t q,DWORD thread){
 if(detail_finished)return;
 if(!detail_owner)detail_owner=thread;
 if(thread!=detail_owner||detail_tick_count==65536){detail_failed=true;return;}
 detail_ticks[detail_tick_count++]=q;
}
static void detail_begin(unsigned tag){
 if(detail_finished)return;
 if(!detail_owner||GetCurrentThreadId()!=detail_owner||tag>=128||detail_active[tag]){detail_failed=true;return;}
 detail_active[tag]=true;detail_start[tag]=detail_now();
}
static void detail_end(unsigned tag){
 const auto end=detail_now();if(detail_finished)return;
 if(tag>=128||!detail_active[tag]||GetCurrentThreadId()!=detail_owner||detail_span_count==32768){detail_failed=true;return;}
 detail_spans[detail_span_count++]={detail_start[tag],end,tag,detail_owner};detail_active[tag]=false;
}
static void detail_finish(const wchar_t* module_log){
 if(detail_finished)return;detail_finished=true;
 for(unsigned i=0;i<128;++i)if(detail_active[i])detail_failed=true;
 if(detail_owner!=GetCurrentThreadId())detail_failed=true;
 wchar_t path[MAX_PATH];wcscpy_s(path,module_log);auto slash=wcsrchr(path,L'\\');if(!slash)return;
 wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"profile-detail.bin");
 LARGE_INTEGER f;QueryPerformanceFrequency(&f);
 DetailHeader header={{'M','2','B','P','R','F','2',0},GetCurrentProcessId(),detail_owner,f.QuadPart,detail_tick_count,detail_span_count,detail_failed?1U:0U,0};
 HANDLE h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);
 DWORD n=0;bool ok=h!=INVALID_HANDLE_VALUE;
 if(ok)ok=WriteFile(h,&header,sizeof(header),&n,nullptr)&&n==sizeof(header);
 const DWORD ticks_size=detail_tick_count*sizeof(int64_t),spans_size=detail_span_count*sizeof(DetailSpan);
 if(ok)ok=WriteFile(h,detail_ticks,ticks_size,&n,nullptr)&&n==ticks_size;
 if(ok)ok=WriteFile(h,detail_spans,spans_size,&n,nullptr)&&n==spans_size;
 if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);
 if(!ok){wcscpy_s(slash+1,MAX_PATH-size_t(slash+1-path),L"profile-detail-io-error.txt");
  h=CreateFileW(path,GENERIC_WRITE,FILE_SHARE_READ,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);
 }
}

extern "C" __declspec(dllexport) int profile_begin_0(void*){detail_begin(0);return 0;}
extern "C" __declspec(dllexport) int profile_end_0(void*){detail_end(0);return 0;}

extern "C" __declspec(dllexport) int profile_begin_1(void*){detail_begin(1);return 0;}
extern "C" __declspec(dllexport) int profile_end_1(void*){detail_end(1);return 0;}

extern "C" __declspec(dllexport) int profile_begin_2(void*){detail_begin(2);return 0;}
extern "C" __declspec(dllexport) int profile_end_2(void*){detail_end(2);return 0;}

extern "C" __declspec(dllexport) int profile_begin_3(void*){detail_begin(3);return 0;}
extern "C" __declspec(dllexport) int profile_end_3(void*){detail_end(3);return 0;}

extern "C" __declspec(dllexport) int profile_begin_4(void*){detail_begin(4);return 0;}
extern "C" __declspec(dllexport) int profile_end_4(void*){detail_end(4);return 0;}

extern "C" __declspec(dllexport) int profile_begin_5(void*){detail_begin(5);return 0;}
extern "C" __declspec(dllexport) int profile_end_5(void*){detail_end(5);return 0;}

extern "C" __declspec(dllexport) int profile_begin_6(void*){detail_begin(6);return 0;}
extern "C" __declspec(dllexport) int profile_end_6(void*){detail_end(6);return 0;}

extern "C" __declspec(dllexport) int profile_begin_7(void*){detail_begin(7);return 0;}
extern "C" __declspec(dllexport) int profile_end_7(void*){detail_end(7);return 0;}

extern "C" __declspec(dllexport) int profile_begin_8(void*){detail_begin(8);return 0;}
extern "C" __declspec(dllexport) int profile_end_8(void*){detail_end(8);return 0;}

extern "C" __declspec(dllexport) int profile_begin_9(void*){detail_begin(9);return 0;}
extern "C" __declspec(dllexport) int profile_end_9(void*){detail_end(9);return 0;}

extern "C" __declspec(dllexport) int profile_begin_10(void*){detail_begin(10);return 0;}
extern "C" __declspec(dllexport) int profile_end_10(void*){detail_end(10);return 0;}

extern "C" __declspec(dllexport) int profile_begin_11(void*){detail_begin(11);return 0;}
extern "C" __declspec(dllexport) int profile_end_11(void*){detail_end(11);return 0;}

extern "C" __declspec(dllexport) int profile_begin_12(void*){detail_begin(12);return 0;}
extern "C" __declspec(dllexport) int profile_end_12(void*){detail_end(12);return 0;}

extern "C" __declspec(dllexport) int profile_begin_13(void*){detail_begin(13);return 0;}
extern "C" __declspec(dllexport) int profile_end_13(void*){detail_end(13);return 0;}

extern "C" __declspec(dllexport) int profile_begin_14(void*){detail_begin(14);return 0;}
extern "C" __declspec(dllexport) int profile_end_14(void*){detail_end(14);return 0;}

extern "C" __declspec(dllexport) int profile_begin_15(void*){detail_begin(15);return 0;}
extern "C" __declspec(dllexport) int profile_end_15(void*){detail_end(15);return 0;}

extern "C" __declspec(dllexport) int profile_begin_16(void*){detail_begin(16);return 0;}
extern "C" __declspec(dllexport) int profile_end_16(void*){detail_end(16);return 0;}

extern "C" __declspec(dllexport) int profile_begin_17(void*){detail_begin(17);return 0;}
extern "C" __declspec(dllexport) int profile_end_17(void*){detail_end(17);return 0;}

extern "C" __declspec(dllexport) int profile_begin_18(void*){detail_begin(18);return 0;}
extern "C" __declspec(dllexport) int profile_end_18(void*){detail_end(18);return 0;}

extern "C" __declspec(dllexport) int profile_begin_19(void*){detail_begin(19);return 0;}
extern "C" __declspec(dllexport) int profile_end_19(void*){detail_end(19);return 0;}

extern "C" __declspec(dllexport) int profile_begin_20(void*){detail_begin(20);return 0;}
extern "C" __declspec(dllexport) int profile_end_20(void*){detail_end(20);return 0;}

extern "C" __declspec(dllexport) int profile_begin_21(void*){detail_begin(21);return 0;}
extern "C" __declspec(dllexport) int profile_end_21(void*){detail_end(21);return 0;}

extern "C" __declspec(dllexport) int profile_begin_22(void*){detail_begin(22);return 0;}
extern "C" __declspec(dllexport) int profile_end_22(void*){detail_end(22);return 0;}

extern "C" __declspec(dllexport) int profile_begin_23(void*){detail_begin(23);return 0;}
extern "C" __declspec(dllexport) int profile_end_23(void*){detail_end(23);return 0;}

extern "C" __declspec(dllexport) int profile_begin_24(void*){detail_begin(24);return 0;}
extern "C" __declspec(dllexport) int profile_end_24(void*){detail_end(24);return 0;}

extern "C" __declspec(dllexport) int profile_begin_25(void*){detail_begin(25);return 0;}
extern "C" __declspec(dllexport) int profile_end_25(void*){detail_end(25);return 0;}

extern "C" __declspec(dllexport) int profile_begin_26(void*){detail_begin(26);return 0;}
extern "C" __declspec(dllexport) int profile_end_26(void*){detail_end(26);return 0;}

extern "C" __declspec(dllexport) int profile_begin_27(void*){detail_begin(27);return 0;}
extern "C" __declspec(dllexport) int profile_end_27(void*){detail_end(27);return 0;}

extern "C" __declspec(dllexport) int profile_begin_28(void*){detail_begin(28);return 0;}
extern "C" __declspec(dllexport) int profile_end_28(void*){detail_end(28);return 0;}

extern "C" __declspec(dllexport) int profile_begin_29(void*){detail_begin(29);return 0;}
extern "C" __declspec(dllexport) int profile_end_29(void*){detail_end(29);return 0;}

extern "C" __declspec(dllexport) int profile_begin_30(void*){detail_begin(30);return 0;}
extern "C" __declspec(dllexport) int profile_end_30(void*){detail_end(30);return 0;}

extern "C" __declspec(dllexport) int profile_begin_31(void*){detail_begin(31);return 0;}
extern "C" __declspec(dllexport) int profile_end_31(void*){detail_end(31);return 0;}

extern "C" __declspec(dllexport) int profile_begin_32(void*){detail_begin(32);return 0;}
extern "C" __declspec(dllexport) int profile_end_32(void*){detail_end(32);return 0;}

extern "C" __declspec(dllexport) int profile_begin_33(void*){detail_begin(33);return 0;}
extern "C" __declspec(dllexport) int profile_end_33(void*){detail_end(33);return 0;}

extern "C" __declspec(dllexport) int profile_begin_34(void*){detail_begin(34);return 0;}
extern "C" __declspec(dllexport) int profile_end_34(void*){detail_end(34);return 0;}

extern "C" __declspec(dllexport) int profile_begin_35(void*){detail_begin(35);return 0;}
extern "C" __declspec(dllexport) int profile_end_35(void*){detail_end(35);return 0;}

extern "C" __declspec(dllexport) int profile_begin_36(void*){detail_begin(36);return 0;}
extern "C" __declspec(dllexport) int profile_end_36(void*){detail_end(36);return 0;}

extern "C" __declspec(dllexport) int profile_begin_37(void*){detail_begin(37);return 0;}
extern "C" __declspec(dllexport) int profile_end_37(void*){detail_end(37);return 0;}
