"""Read-only Toolhelp process/module trace around an existing guarded test runner.
No debugger attachment, process control, service/registry/Steam changes.
"""
import argparse,ctypes,json,subprocess,sys,time,threading
from ctypes import wintypes as W
from pathlib import Path
K=ctypes.WinDLL('kernel32',use_last_error=True)
class PE(ctypes.Structure):
    _fields_=[('size',W.DWORD),('usage',W.DWORD),('pid',W.DWORD),('heap',ctypes.c_size_t),
              ('module',W.DWORD),('threads',W.DWORD),('parent',W.DWORD),('priority',W.LONG),
              ('flags',W.DWORD),('name',W.WCHAR*260)]
class ME(ctypes.Structure):
    _fields_=[('size',W.DWORD),('moduleid',W.DWORD),('pid',W.DWORD),('globalrefs',W.DWORD),
        ('refs',W.DWORD),('base',ctypes.c_void_p),('bytes',W.DWORD),('module',W.HMODULE),
        ('name',W.WCHAR*256),('path',W.WCHAR*260)]
K.CreateToolhelp32Snapshot.argtypes=[W.DWORD,W.DWORD];K.CreateToolhelp32Snapshot.restype=W.HANDLE
K.Process32FirstW.argtypes=[W.HANDLE,ctypes.POINTER(PE)];K.Process32NextW.argtypes=K.Process32FirstW.argtypes
K.Module32FirstW.argtypes=[W.HANDLE,ctypes.POINTER(ME)];K.Module32NextW.argtypes=K.Module32FirstW.argtypes
K.CloseHandle.argtypes=[W.HANDLE]
K.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];K.OpenProcess.restype=W.HANDLE
K.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,ctypes.POINTER(W.DWORD)]
K.GetProcessTimes.argtypes=[W.HANDLE]+[ctypes.POINTER(W.FILETIME)]*4
BAD=ctypes.c_void_p(-1).value
def processes():
    handle=K.CreateToolhelp32Snapshot(2,0)
    if handle==BAD:raise OSError(ctypes.get_last_error())
    rows=[]
    try:
        e=PE();e.size=ctypes.sizeof(e);ok=K.Process32FirstW(handle,ctypes.byref(e))
        while ok:
            if e.name.lower() in ('pineapple-win64-shipping.exe','werfault.exe','werfaultsecure.exe'):
                rows.append({'pid':e.pid,'parent_pid':e.parent,'name':e.name,'threads':e.threads})
            ok=K.Process32NextW(handle,ctypes.byref(e))
    finally:K.CloseHandle(handle)
    return rows
def identity(pid):
    h=K.OpenProcess(0x1000,False,pid)
    if not h:return {'identity_error':ctypes.get_last_error()}
    try:
        b=ctypes.create_unicode_buffer(32768);n=W.DWORD(len(b));times=[W.FILETIME()for _ in range(4)]
        row={}
        if K.QueryFullProcessImageNameW(h,0,b,ctypes.byref(n)):row['path']=b.value
        else:row['path_error']=ctypes.get_last_error()
        if K.GetProcessTimes(h,*[ctypes.byref(t)for t in times]):
            row['creation_filetime']=(times[0].dwHighDateTime<<32)|times[0].dwLowDateTime
        return row
    finally:K.CloseHandle(h)
def modules(pid):
    h=K.CreateToolhelp32Snapshot(0x18,pid)
    if h==BAD:return {'error':ctypes.get_last_error()}
    try:
        m=ME();m.size=ctypes.sizeof(m);ok=K.Module32FirstW(h,ctypes.byref(m));rows=[]
        while ok:
            rows.append({'name':m.name,'path':m.path,'base':m.base,'bytes':m.bytes})
            ok=K.Module32NextW(h,ctypes.byref(m))
        return rows
    finally:K.CloseHandle(h)
class Watch:
    def __init__(self,destination,expected):
        self.stop=threading.Event();self.error=None;self.games=set();self.expected=str(expected).lower();self.seen={}
        def work():
            try:
                with Path(destination).open('x',encoding='utf-8') as f:
                    def emit(e):f.write(json.dumps({'utc_ns':time.time_ns(),**e})+'\n');f.flush()
                    lastmods=0
                    while not self.stop.is_set():
                        live=processes();ids={r['pid']for r in live}
                        for r in live:
                            pid=r['pid']
                            if r['name'].lower()=='pineapple-win64-shipping.exe':self.games.add(pid)
                            if pid not in self.seen:
                                self.seen[pid]=identity(pid);emit({'event':'first_seen',**r,**self.seen[pid],'parent':identity(r['parent_pid'])})
                            if self.seen[pid].get('path','').lower()==self.expected and time.monotonic()-lastmods>=.5:
                                emit({'event':'modules','pid':pid,'modules':modules(pid)});lastmods=time.monotonic()
                        for pid in set(self.seen)-ids:emit({'event':'disappeared','pid':pid});self.seen.pop(pid)
                        self.stop.wait(.02)
            except Exception as e:self.error=repr(e)
        self.thread=threading.Thread(target=work,daemon=True);self.thread.start()
    def close(self):self.stop.set();self.thread.join(timeout=2)
