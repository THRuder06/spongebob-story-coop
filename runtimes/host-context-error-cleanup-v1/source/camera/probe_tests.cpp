// Offline forwarding/lifetime-boundary tests; not simulated multiplayer success.
#include "camera.cpp"
#include <assert.h>
#include <string>
static unsigned calls=0;
static bool fake_pitch(void* self,void* target,float dt,Rotation* rotation,Rotation* delta){
    assert(self==nullptr&&target==(void*)0x1234&&dt==0.25f);
    ++calls;rotation->pitch+=delta->pitch;delta->pitch=0;return true;
}
static void fake_arm(void* self,bool a,bool b,bool c,float dt){
    assert(self==nullptr&&a&&!b&&c&&dt==0.125f);++calls;
}
static std::string contents(const wchar_t* p){FILE* f=nullptr;_wfopen_s(&f,p,L"rb");assert(f);char b[1024]={};size_t n=fread(b,1,1023,f);fclose(f);return std::string(b,n);}
int wmain(int argc,wchar_t** argv){
    assert(argc==2);wchar_t folder[MAX_PATH];swprintf_s(folder,L"%s\\probe-test-%llu",argv[1],GetTickCount64());
    assert(CreateDirectoryW(folder,nullptr));swprintf_s(log_path,L"%s\\camera-lifecycle.jsonl",folder);
    pitch_original=&fake_pitch;arm_original=&fake_arm;owner_thread=GetCurrentThreadId();
    Rotation r={10,20,30},d={5,6,7};
    assert(writer_pitch(nullptr,(void*)0x1234,0.25f,&r,&d));
    assert(calls==1&&r.pitch==15&&d.pitch==0&&r.yaw==20&&d.yaw==6);
    assert(writer_count==2&&writer_rows[0].phase==0&&writer_rows[1].phase==1&&writer_rows[1].result);
    writer_arm(nullptr,true,false,true,0.125f);assert(calls==2&&writer_count==4);
    owner_thread=GetCurrentThreadId()+1;
    assert(writer_pitch(nullptr,(void*)0x1234,0.25f,&r,&d));
    writer_arm(nullptr,true,false,true,0.125f);
    assert(calls==4&&writer_count==4&&writer_wrong_thread);
    owner_thread=GetCurrentThreadId();writer_count=8192;
    writer_arm(nullptr,true,false,true,0.125f);assert(calls==5&&writer_overflow&&writer_count==8192);
    writer_count=0;
    void* slot=(void*)&fake_arm;
    assert(!exchange(&slot,(void*)&fake_pitch,(void*)&writer_arm)&&slot==(void*)&fake_arm);
    assert(exchange(&slot,(void*)&fake_arm,(void*)&writer_arm));
    assert(exchange(&slot,(void*)&writer_arm,(void*)&fake_arm)&&slot==(void*)&fake_arm);
    wchar_t req[MAX_PATH],failure[MAX_PATH];swprintf_s(req,L"%s\\ui-input-sample.txt",folder);
    swprintf_s(failure,L"%s\\ui-input-failure.json",folder);
    FILE* f=nullptr;_wfopen_s(&f,req,L"wb");assert(f);fputs("1 A B\n",f);fclose(f);
    HANDLE locked=CreateFileW(req,GENERIC_READ,0,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);assert(locked!=INVALID_HANDLE_VALUE);
    assert(!ui_input_sample(log_path));CloseHandle(locked);
    auto first=contents(failure);assert(first.find("request_open")!=std::string::npos);
    assert(!ui_input_failure(log_path,"later_failure",2,0,0));assert(contents(failure)==first);
    // Each independent case uses a fresh output folder, preserving every receipt.
    wchar_t folder2[MAX_PATH],log2[MAX_PATH],req2[MAX_PATH],failure2[MAX_PATH];
    swprintf_s(folder2,L"%s\\log-denied",folder);assert(CreateDirectoryW(folder2,nullptr));
    swprintf_s(log2,L"%s\\camera-lifecycle.jsonl",folder2);swprintf_s(req2,L"%s\\ui-input-sample.txt",folder2);
    swprintf_s(failure2,L"%s\\ui-input-failure.json",folder2);
    _wfopen_s(&f,req2,L"wb");assert(f);fputs("2 A B\n",f);fclose(f);
    locked=CreateFileW(log2,GENERIC_WRITE,0,nullptr,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,nullptr);assert(locked!=INVALID_HANDLE_VALUE);
    assert(!ui_input_sample(log2));CloseHandle(locked);
    assert(contents(failure2).find("log_open")!=std::string::npos);
    uint64_t values[3]={};assert(!ui_request("bad",3,values));assert(ui_request("7 ABC DEF\n",10,values));
    puts("PASS: native ABI forwarding/return/stack argument, exactly once, wrong-thread passthrough, bounded overflow, CAS ownership, first UI I/O failure and immutable receipt. OFFLINE ONLY.");
}
