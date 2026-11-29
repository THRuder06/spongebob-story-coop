"""Exact app cache content guard; never writes sources or changes baseline hashes."""
import hashlib
import os
from pathlib import Path
import re
import stat

MAX_CACHE_BYTES=1024*1024

def signature(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_nlink,
            getattr(s,'st_file_attributes',0))

def verify_cache(scope, root, baseline, observed, reader=None):
    receipt={'scope':scope,'path':'remotecache.vdf','accepted':False}
    try:
        root=Path(root)
        if re.fullmatch(r'steam_app_[0-9]+',scope) is None or root.name!='969990':
            raise ValueError('wrong_scope')
        size=baseline['size'];expected=baseline['sha256']
        if not 0<size<=MAX_CACHE_BYTES or re.fullmatch('[0-9a-f]{64}',expected) is None:
            raise ValueError('invalid_baseline')
        path=root/'remotecache.vdf'
        for item in (path,*path.parents):
            if item.is_symlink() or item.is_junction():raise ValueError('linked_path')
        before=path.stat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink!=1
                or getattr(before,'st_file_attributes',0)&0x400):
            raise ValueError('not_plain_file')
        if before.st_size!=size or observed!={'size':before.st_size,'mtime_ns':before.st_mtime_ns}:
            raise ValueError('changed_since_metadata_poll')
        with path.open('rb') as handle:
            opened=os.fstat(handle.fileno())
            if signature(before)!=signature(opened):raise ValueError('replaced_before_read')
            data=handle.read(size+1) if reader is None else reader(handle,size+1)
            after=os.fstat(handle.fileno())
        current=path.stat()
        if signature(before)!=signature(after) or signature(after)!=signature(current):
            raise ValueError('unstable_read')
        digest=hashlib.sha256(data).hexdigest()
        receipt.update(observed_metadata=observed.copy(),baseline_sha256=expected,observed_sha256=digest)
        if len(data)!=size or digest!=expected:raise ValueError('cache_content_changed')
        receipt.update(accepted=True,reason='same_content_stable_read',
                       metadata_changed=before.st_mtime_ns!=baseline['mtime_ns'])
    except (OSError,ValueError,KeyError,TypeError) as exc:
        receipt['reason']=str(exc)
    return receipt

def evaluate(scope,root,content_baseline,observed,changed):
    """All other changed paths remain fatal; verify the exact cache on EVERY poll."""
    if re.fullmatch(r'steam_app_[0-9]+',scope) is None:
        return changed,None
    if any(p!='remotecache.vdf' for p in changed) or 'remotecache.vdf' not in content_baseline:
        return changed,None
    receipt=verify_cache(scope,root,content_baseline['remotecache.vdf'],observed.get('remotecache.vdf'))
    return ([] if receipt['accepted'] else ['remotecache.vdf']),receipt
