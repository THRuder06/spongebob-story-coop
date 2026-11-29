"""Bounded one-process probe, user-approved simplified precautions; not full isolation.
Never edits originals/backups. Cloud confirmation is manual, not inferred from flags.
"""
import argparse, ctypes, datetime, hashlib, json, os, subprocess, sys, time
from ctypes import wintypes as W
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT
CLONE=ROOT/'dev-game'
EXE=CLONE/'Pineapple/Binaries/Win64/Pineapple-Win64-Shipping.exe'
EXPECTED='ca03a5125827258c96122215272526a03b57ffa49bfee6d3261c380f04748c48'
sys.path.insert(0,str(ROOT/'vendor'))
import gameslot

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while b:=f.read(4*1024*1024): h.update(b)
    return h.hexdigest()

def write(p,obj): p.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')

def inventory(root, hashes=True):
    result={}
    if not root.exists(): return result
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or p.is_junction(): raise RuntimeError('Unexpected linked path: '+str(p))
        if p.is_file():
            s=p.stat()
            result[str(p.relative_to(root))]={'size':s.st_size,'mtime_ns':s.st_mtime_ns}
            if hashes: result[str(p.relative_to(root))]['sha256']=digest(p)
    return result

def changes(before,after,content_only=False):
    def same(a,b):
        return a==b if not content_only else (a and b and a.get('size')==b.get('size') and a.get('sha256')==b.get('sha256'))
    return [p for p in sorted(set(before)|set(after)) if not same(before.get(p),after.get(p))]

user32=ctypes.WinDLL('user32',use_last_error=True)
kernel32=ctypes.WinDLL('kernel32',use_last_error=True)
CALLBACK=ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
user32.EnumWindows.argtypes=[CALLBACK,W.LPARAM]
user32.GetWindowThreadProcessId.argtypes=[W.HWND,ctypes.POINTER(W.DWORD)]
user32.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,ctypes.c_int]
user32.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,ctypes.c_int]
user32.GetClientRect.argtypes=[W.HWND,ctypes.POINTER(W.RECT)]
user32.PostMessageW.argtypes=[W.HWND,W.UINT,W.WPARAM,W.LPARAM]

def windows(pid,close=False):
    rows=[]
    @CALLBACK
    def visit(hwnd,_):
        owner=W.DWORD(); user32.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
        if owner.value==pid:
            text=ctypes.create_unicode_buffer(1024); user32.GetWindowTextW(hwnd,text,1024)
            cls=ctypes.create_unicode_buffer(256); user32.GetClassNameW(hwnd,cls,256)
            rect=W.RECT(); user32.GetClientRect(hwnd,ctypes.byref(rect))
            rows.append({'title':text.value,'class':cls.value,'visible':bool(user32.IsWindowVisible(hwnd)),
                         'client_size':[rect.right-rect.left,rect.bottom-rect.top]})
            if close and cls.value.startswith('UnrealWindow'): user32.PostMessageW(hwnd,0x0010,0,0)
        return True
    user32.EnumWindows(visit,0)
    return rows
