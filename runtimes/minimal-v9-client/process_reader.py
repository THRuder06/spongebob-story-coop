"""Build-pinned read-only memory capture plus opt-in own-host bridge IPC.
No remote-memory writes, public lookup, native join or fabricated result.
Heap scan is limited to 2 GiB/35 seconds and retains only matching session objects.
"""
import ctypes
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
M1A=ROOT.parent/'spongebob-m1a'
EXPECTED='ca03a5125827258c96122215272526a03b57ffa49bfee6d3261c380f04748c48'

class MBI(ctypes.Structure):
    _fields_=[('BaseAddress',ctypes.c_void_p),('AllocationBase',ctypes.c_void_p),
              ('AllocationProtect',W.DWORD),('RegionSize',ctypes.c_size_t),
              ('State',W.DWORD),('Protect',W.DWORD),('Type',W.DWORD)]

class Reader:
    def __init__(self,info):
        self.k=ctypes.WinDLL('kernel32',use_last_error=True)
        self.k.OpenProcess.argtypes=[W.DWORD,W.BOOL,W.DWORD];self.k.OpenProcess.restype=W.HANDLE
        self.k.CloseHandle.argtypes=[W.HANDLE]
        self.k.ReadProcessMemory.argtypes=[W.HANDLE,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
        self.k.VirtualQueryEx.argtypes=[W.HANDLE,ctypes.c_void_p,ctypes.POINTER(MBI),ctypes.c_size_t]
        self.k.VirtualQueryEx.restype=ctypes.c_size_t
        self.k.QueryFullProcessImageNameW.argtypes=[W.HANDLE,W.DWORD,W.LPWSTR,ctypes.POINTER(W.DWORD)]
        self.h=self.k.OpenProcess(0x1010,False,info['pid']);assert self.h
        b=ctypes.create_unicode_buffer(32768);n=W.DWORD(len(b))
        assert self.k.QueryFullProcessImageNameW(self.h,0,b,ctypes.byref(n))
        expected=Path(info['argv'][0]).resolve()
        assert Path(b.value).resolve()==expected==Path(info['argv'][0]).resolve()
        with expected.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==EXPECTED
        ps=ctypes.WinDLL('psapi');ps.EnumProcessModules.argtypes=[W.HANDLE,ctypes.POINTER(W.HMODULE),W.DWORD,ctypes.POINTER(W.DWORD)]
        mods=(W.HMODULE*1024)();needed=W.DWORD();assert ps.EnumProcessModules(self.h,mods,ctypes.sizeof(mods),ctypes.byref(needed))
        self.base=mods[0]
    def read(self,a,n):
        assert 0x10000<a<0x7fffffffffff and 0<n<=1048576
        b=ctypes.create_string_buffer(n);got=ctypes.c_size_t()
        if not self.k.ReadProcessMemory(self.h,a,b,n,ctypes.byref(got)) or got.value!=n:raise ValueError('unreadable')
        return b.raw
    def q(self,a):return struct.unpack('<Q',self.read(a,8))[0]
    def scan_sessions(self):
        start=time.monotonic();scanned=0;address=0;found=[];needle=struct.pack('<Q',self.base+0x250ada8)
        while address<0x7fffffffffff:
            if scanned>=2*1024**3 or time.monotonic()-start>35:break
            m=MBI()
            if not self.k.VirtualQueryEx(self.h,address,ctypes.byref(m),ctypes.sizeof(m)):break
            end=(m.BaseAddress or 0)+m.RegionSize
            if end<=address:break
            if m.State==0x1000 and m.Type==0x20000 and m.Protect in (4,0x40):
                pos=m.BaseAddress
                while pos<end and scanned<2*1024**3 and time.monotonic()-start<=35:
                    size=min(1048576,end-pos);scanned+=size
                    try:data=self.read(pos,size)
                    except ValueError:pos+=size;continue
                    offset=0
                    while True:
                        offset=data.find(needle,offset)
                        if offset<0:break
                        a=pos+offset;offset+=8
                        if a%8:continue
                        try:
                            subsystem=self.q(a+0x1a0)
                            if self.q(subsystem+0xe0)==a:found.append(a)
                        except (ValueError,AssertionError):pass
                    pos+=size
            address=end
        return list(set(found)),{'bytes_scanned':scanned,'seconds':round(time.monotonic()-start,3)}
