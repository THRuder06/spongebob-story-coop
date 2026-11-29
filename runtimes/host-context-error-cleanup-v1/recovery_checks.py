"""Recognize a fully restored deployment without accepting unknown file states."""
from pathlib import Path
import package as pkg

def already_restored(win, run, records):
    if not records:
        raise ValueError('Empty deployment receipt; preserve for review')
    win=pkg.plain(win);run=pkg.plain(run)
    restored=True
    for relative, record in records.items():
        destination=pkg.plain(win/relative)
        if not destination.is_relative_to(win):
            raise ValueError('Deployment escapes copy')
        backup=record['before'];before_hash=record['before_sha256']
        if backup:
            expected=pkg.plain(run/'deployment-before'/relative)
            if not expected.is_relative_to(run/'deployment-before') or pkg.plain(backup)!=expected:
                raise ValueError('Backup path mismatch')
            if pkg.sha(expected)!=before_hash:
                raise ValueError('Deployment backup changed')
        elif before_hash is not None:
            raise ValueError('Inconsistent absent-file receipt')
        current=pkg.sha(destination) if destination.exists() else None
        if destination.exists() and destination.stat().st_nlink!=1:
            raise ValueError('Linked deployment destination')
        restored=restored and current==before_hash
    return restored
