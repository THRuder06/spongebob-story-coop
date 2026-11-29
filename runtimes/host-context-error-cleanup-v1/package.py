"""Private portable test installation. No downloads or original-file writes."""
import argparse, hashlib, json, os, re, shutil, struct, sys, uuid, zipfile
from pathlib import Path

BASE=Path(__file__).resolve().parent
REL=Path('Pineapple/Binaries/Win64/Pineapple-Win64-Shipping.exe')
EXE_HASH='ca03a5125827258c96122215272526a03b57ffa49bfee6d3261c380f04748c48'
ZIP_HASH='4b47d4bceddd2f561a4e395bfa00924ccfc945af576a2d0c613e6537846c57ec'
LOADER={'UE4SS.dll':'8ac18fbffc1ef96b0662d4a2d537b3f224c26d65caaba7989a9404c566102b26',
        'dwmapi.dll':'ce596412befa68c30b7f88f65beb77d9bdad55e9b96a276a5a9cf690c63f24bb'}
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,data):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8');tmp.replace(p)
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def plain(p):
    p=Path(p).absolute()
    for x in (p,*p.parents):
        if x.exists() and (x.is_symlink() or x.is_junction()):raise ValueError('Linked path refused: '+str(x))
    return p.resolve()
def separate(a,b):return a!=b and not a.is_relative_to(b) and not b.is_relative_to(a)
def files(root):
    if not root.exists():return []
    result=[]
    for p in root.rglob('*'):
        plain(p)
        if p.is_file():result.append(p)
    return result
def game_identity(original,dev):
    manifest=original.parents[1]/'appmanifest_969990.acf'
    s=manifest.read_text(encoding='utf-8')
    if not re.search(r'"appid"\s+"969990"',s) or not re.search(r'"buildid"\s+"5916469"',s):raise ValueError('Unsupported Steam build')
    for root in (original,dev):
        exe=plain(root/REL)
        if sha(exe)!=EXE_HASH or exe.stat().st_nlink!=1:raise ValueError('Executable mismatch or hardlink')
        with exe.open('rb') as f:
            if f.read(2)!=b'MZ':raise ValueError('Not PE')
            f.seek(0x3c);off=struct.unpack('<I',f.read(4))[0];f.seek(off)
            if f.read(6)!=b'PE\0\0d\x86':raise ValueError('Not AMD64')
    return {'app':'969990','build':'5916469','exe_sha256':EXE_HASH}
def verify_package():
    manifest=read(BASE/'manifest.json')
    for name,h in manifest['files'].items():
        p=plain(BASE/name)
        if not p.is_relative_to(BASE) or sha(p)!=h:raise ValueError('Package integrity: '+name)
    return manifest
def load(work):
    work=plain(work);c=read(work/'installation.json')
    if c['schema']!='storycoop-install-v1' or c['work']!=str(work):raise ValueError('Installation moved or invalid')
    original,dev=plain(c['original']),plain(c['dev'])
    if not separate(original,dev) or not separate(original,work) or not dev.is_relative_to(work):raise ValueError('Unsafe roots')
    if plain(c['profile'])!=work/'profile/runtime-user' or plain(c['loader'])!=work/'portable-loader':raise ValueError('Unsafe profile or loader path')
    if plain(os.environ['LOCALAPPDATA'])/'Pineapple'/'Saved'!=Path(c['original_saved']):raise ValueError('Windows user/profile changed')
    return c
def validate(c):
    if sys.version_info<(3,12) or sys.maxsize<2**32 or os.name!='nt':raise ValueError('Requires64-bit Windows Python3.12+')
    verify_package();game_identity(Path(c['original']),Path(c['dev']))
    for name in ['msvcp140.dll','msvcp140_atomic_wait.dll','vcruntime140.dll','vcruntime140_1.dll','ucrtbase.dll','D3DCompiler_47.dll']:
        if not (Path(os.environ['SystemRoot'])/'System32'/name).is_file():raise ValueError('Missing system dependency; no automatic install: '+name)
    for name,record in c['assets'].items():
        a=Path(c['original'])/name;b=Path(c['dev'])/name
        if not a.is_file() or not b.is_file() or b.stat().st_nlink!=1:raise ValueError('Missing/shared asset: '+name)
        if a.stat().st_size!=record['size'] or b.stat().st_size!=record['size']:raise ValueError('Asset size changed: '+name)
    for n,h in c['backup_hashes'].items():
        if sha(Path(c['work'])/n)!=h:raise ValueError('Protected backup changed')
    return True
def install(a):
    verify_package()
    if sys.version_info<(3,12) or sys.maxsize<2**32 or os.name!='nt':raise ValueError('Requires64-bit Windows Python3.12+')
    original,work,userdata=plain(a.game),plain(a.workspace),plain(a.steam_userdata)
    if not original.is_dir() or not userdata.is_dir():raise ValueError('Game/userdata directory missing')
    game_identity(original,original)
    if not separate(original,work) or not separate(userdata,work):raise ValueError('Workspace intersects originals')
    if (work/'installation.json').exists():raise ValueError('Already installed; use verify')
    # Explicit adoption is for the existing approved development environment.
    dev=plain(a.existing_copy) if a.existing_copy else work/'dev-game'
    if not dev.is_relative_to(work) or not separate(original,dev):raise ValueError('Copy must be inside workspace')
    if not a.existing_copy and dev.exists():raise ValueError('Destination already exists')
    if sha(a.ue4ss_zip)!=ZIP_HASH or Path(a.ue4ss_zip).stat().st_size!=5523402:raise ValueError('UE4SS archive pin mismatch')
    saved=plain(Path(os.environ['LOCALAPPDATA'])/'Pineapple/Saved')
    if not separate(saved,work):raise ValueError('Workspace intersects saves')
    work.mkdir(parents=True,exist_ok=True)
    backup=work/('portable-backups-'+uuid.uuid4().hex);backup.mkdir()
    backup_hashes={}
    for prefix,folder in [('saved',saved),('steam-app',userdata)]:
        selected=files(folder) if prefix=='saved' else [p for child in userdata.glob('*/969990') for p in files(child)]
        for src in selected:
            dst=backup/prefix/src.relative_to(folder);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
            backup_hashes[str(dst.relative_to(work))]=sha(dst)
            if sha(src)!=backup_hashes[str(dst.relative_to(work))]:raise ValueError('Backup verification failed')
    # Copy real files, never hardlink; reject linked source trees first.
    assets={};sources=files(original)
    if not a.existing_copy and shutil.disk_usage(work).free<sum(x.stat().st_size for x in sources)+1024**3:raise ValueError('Insufficient space for a real game copy and1GiB reserve')
    for src in sources:
        rel=src.relative_to(original);h=sha(src);dst=dev/rel
        if not a.existing_copy:
            dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        if not dst.is_file() or dst.stat().st_nlink!=1 or sha(dst)!=h:raise ValueError('Copy mismatch: '+str(rel))
        assets[str(rel)]={'sha256':h,'size':src.stat().st_size}
    game_identity(original,dev)
    loader=work/'portable-loader';loader.mkdir(exist_ok=False)
    with zipfile.ZipFile(a.ue4ss_zip) as z:
        for name,h in LOADER.items():
            data=z.read(name)
            if hashlib.sha256(data).hexdigest()!=h:raise ValueError('Loader member mismatch')
            (loader/name).write_bytes(data)
    config={'schema':'storycoop-install-v1','work':str(work),'original':str(original),'dev':str(dev),
        'original_saved':str(saved),'steam_userdata':str(userdata),'profile':str(work/'profile/runtime-user'),
        'loader':str(loader),'assets':assets,'backup_hashes':backup_hashes,'installation_id':uuid.uuid4().hex,
        'isolation':'SAME_WINDOWS_PROFILE_OVERRIDES_AND_MONITOR_NOT_SANDBOX'}
    write(work/'installation.json',config)
    print(json.dumps({'installed':True,'workspace':str(work),'assets_verified':len(assets),'game_files_in_package':False}))
def uninstall(a):
    c=load(a.workspace);work=Path(c['work'])
    if (work/'active.json').exists():raise ValueError('Active or unclean run; use recover first')
    # Runs restore the development copy; uninstall retains game copies/backups/logs.
    for name,h in LOADER.items():
        p=plain(Path(c['loader'])/name)
        if not p.is_relative_to(work) or sha(p)!=h:raise ValueError('Loader changed; preserve for review')
    for name in LOADER:(Path(c['loader'])/name).unlink()
    # Remove only the now-empty owned cache, never recursively delete contents.
    if not any(Path(c['loader']).iterdir()):Path(c['loader']).rmdir()
    (work/'installation.json').rename(work/('uninstalled-'+uuid.uuid4().hex+'.json'))
    print('UNINSTALLED: loader cache removed; copied game, backups and logs retained; originals untouched')
def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    i=s.add_parser('install');i.add_argument('--game',type=Path,required=True);i.add_argument('--workspace',type=Path,required=True)
    i.add_argument('--steam-userdata',type=Path,required=True);i.add_argument('--ue4ss-zip',type=Path,required=True);i.add_argument('--existing-copy',type=Path)
    for cmd in ['verify','uninstall']:
        q=s.add_parser(cmd);q.add_argument('--workspace',type=Path,required=True)
    a=p.parse_args()
    if a.command=='install':install(a)
    elif a.command=='uninstall':uninstall(a)
    else:validate(load(a.workspace));print('PACKAGE_AND_INSTALLATION_VERIFIED')
if __name__=='__main__':
    try:main()
    except Exception as e:print('FAIL: '+str(e),file=sys.stderr);sys.exit(1)
