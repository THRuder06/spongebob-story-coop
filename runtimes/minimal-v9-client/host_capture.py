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

ROOT=Path(__file__).resolve().parent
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
        expected=(M1A/'dev-game/Pineapple/Binaries/Win64/Pineapple-Win64-Shipping.exe').resolve()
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

def capture(run):
    run=Path(run).resolve();assert run.is_relative_to((M1A/'runs').resolve())
    info=json.loads((run/'launch.private.json').read_text(encoding='utf-8'))
    log=(Path(info['cwd'])/'UE4SS.log').read_text(encoding='utf-8',errors='replace')
    if '--fault-tests' in sys.argv:
        assert '[M2bNative] LOADED observation_only' in log and '[M2bBridgeTests] START' in log
    anchor=re.findall(r'\[M2bAnchor\] HOST GI=([0-9A-F]+) LP=([0-9A-F]+) PC=([0-9A-F]+) PS=([0-9A-F]+) WORLD=([0-9A-F]+)',log)
    assert len(anchor)==1 and '[M2aHost] WORLD' in log
    anchors=dict(zip(['gi','lp','pc','ps','world'],(int(x,16) for x in anchor[0])))
    reader=Reader(info)
    try:
        candidates,scan=reader.scan_sessions();assert len(candidates)==1,('session_candidates',len(candidates),scan)
        a=candidates[0];header=reader.read(a,0x298)
        ptr,num,cap=struct.unpack_from('<Qii',header,0x1d8);assert 0<num<=cap<=8
        entries=reader.read(ptr,num*0xe8);rows=[]
        for i in range(num):
            b=entries[i*0xe8:(i+1)*0xe8];owner,sessioninfo,localowner=(struct.unpack_from('<Q',b,o)[0] for o in (8,0x98,0xc0))
            row={'index':i,'header_hex':b.hex(),'owner_ptr':owner,'info_ptr':sessioninfo,'local_owner_ptr':localowner}
            for name,p,n in [('owner',owner,0x28),('info',sessioninfo,0x90),('local_owner',localowner,0x28)]:
                if p:row[name+'_hex']=reader.read(p,n).hex()
            rows.append(row)
        uid=reader.read(anchors['ps']+664,40);up=struct.unpack_from('<Q',uid,8)[0]
        result={'evidence':'RUNTIME_READ_ONLY','pid':info['pid'],'image_base':reader.base,'anchors':anchors,
                'session_interface':a,'interface_hex':header.hex(),'sessions':rows,'scan':scan,
                'player_unique_id_repl_hex':uid.hex(),'player_unique_id_hex':reader.read(up,40).hex() if up else None}
        # Re-read the list and identity to reject an obvious concurrent transition.
        assert reader.read(a+0x1d8,16)==header[0x1d8:0x1e8]
        assert reader.read(ptr,num*0xe8)==entries
        dest=run/'native-session.private.json';dest.write_text(json.dumps(result,indent=2),encoding='utf-8')
        assert num==1
        owner_data=bytes.fromhex(rows[0]['owner_hex']);info_data=bytes.fromhex(rows[0]['info_hex'])
        player_data=bytes.fromhex(result['player_unique_id_hex'])
        assert struct.unpack_from('<Q',owner_data)[0]==reader.base+0x250a120
        assert struct.unpack_from('<Q',info_data)[0]==reader.base+0x250a1d0
        assert struct.unpack_from('<Q',info_data,0x30)[0]==reader.base+0x250a120
        owner=struct.unpack_from('<Q',owner_data,24)[0];lobby=struct.unpack_from('<Q',info_data,0x48)[0]
        assert owner==struct.unpack_from('<Q',player_data,24)[0] and lobby>0 and owner>0
        print(json.dumps({'capture':str(dest),'sessions':num,'scan':scan,'named_owner_matches_player':True,'lobby_id_captured':True}))
        if '[M2bNative] LOADED observation_only' in log:
            folder=Path(info['cwd'])/'Mods/M2bNativeBridge'
            assert not (folder/'request.txt').exists() and not (folder/'response.json').exists()
            nonce=time.time_ns()//1000000
            request=f'{nonce} {info["pid"]} {int(time.time())+30} {lobby} {owner} {a} {anchors["ps"]}\n'
            (run/'native-request.private.txt').write_text(request,encoding='ascii')
            (folder/'request.txt').write_text(request,encoding='ascii')
            deadline=time.monotonic()+15
            while time.monotonic()<deadline:
                if (folder/'response.json').exists():
                    response=json.loads((folder/'response.json').read_text())
                    if response.get('request')==str(nonce) and response.get('status')!='awaiting_callback':break
                time.sleep(.1)
            else:raise RuntimeError('native_bridge_timeout')
            (run/'native-api-response.private.json').write_text(json.dumps(response,indent=2))
            assert response['status']=='own_host_verified_callback' and response['owner_id']==str(owner) and response['lobby_id']==str(lobby)
            assert response['local_user_id']==str(owner) and response['pid']==info['pid'] and response['members']==1
            ticket={'schema':'m2b-target-v1','app_id':'969990','build_id':'5916469','host_id':str(owner),
                    'lobby_id':str(lobby),'expires_at':int(time.time())+300,'request_id':'host-'+str(nonce)}
            (run/'verified-host-target.private.json').write_text(json.dumps(ticket,indent=2))
            sys.path.insert(0,str(ROOT))
            from targeted_startup import prepare_verified
            plan=prepare_verified(json.dumps(ticket),response,expected_host=str(owner),now=int(time.time()),opt_in=True)
            (run/'prepared-native-join.private.json').write_text(json.dumps(plan,indent=2))
            (folder/'audit-ready.txt').write_text(str(nonce),encoding='ascii')
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                if (folder/'audit-complete.txt').exists():
                    assert (folder/'audit-complete.txt').read_text().strip()==str(nonce)
                    break
                time.sleep(.1)
            else:raise RuntimeError('policy_audit_timeout')
            print(json.dumps({'native_steam_owner_verified':True,'local_steam_user_matches_player':True,'members':1,'target_exported':True}))
            if '--fault-tests' in sys.argv:
                testroot=Path(info['cwd'])/'Mods/M2bBridgeTests'
                assert not (testroot/'complete.txt').exists()
                for mode in ('timeout','cancel'):
                    dest=testroot/mode/'request.txt';assert not dest.exists()
                    dest.write_text(f'{nonce+1} {info["pid"]} {int(time.time())+30} {lobby} {owner} {a} {anchors["ps"]}\n',encoding='ascii')
                deadline=time.monotonic()+18
                while time.monotonic()<deadline:
                    if (testroot/'complete.txt').exists():break
                    time.sleep(.1)
                else:raise RuntimeError('native_fault_tests_not_complete')
                assert (testroot/'complete.txt').read_text()==f'FAULT_TESTS_COMPLETE {nonce+1}\n'
                print(json.dumps({'fault_injection_tests_complete':True,'real_remote_join':False}))
    finally:reader.k.CloseHandle(reader.h)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);p.add_argument('run',type=Path);a=p.parse_args()
    M1A=a.workspace.resolve();capture(a.run)
