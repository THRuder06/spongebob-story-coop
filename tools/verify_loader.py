"""Verify a separately obtained official UE4SS archive; no extraction/download."""
import argparse
import hashlib
from pathlib import Path
import zipfile

ARCHIVE_SHA256 = "4b47d4bceddd2f561a4e395bfa00924ccfc945af576a2d0c613e6537846c57ec"
SIZE = 5523402
MEMBERS = {"UE4SS.dll": "8ac18fbffc1ef96b0662d4a2d537b3f224c26d65caaba7989a9404c566102b26",
           "dwmapi.dll": "ce596412befa68c30b7f88f65beb77d9bdad55e9b96a276a5a9cf690c63f24bb"}


def verify(path):
    path = Path(path)
    if path.stat().st_size != SIZE or hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Wrong UE4SS_v3.0.1.zip size/hash; do not update pins to bypass")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP CRC failure")
        for name, digest in MEMBERS.items():
            if archive.namelist().count(name) != 1 or hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError("Loader member mismatch")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    verify(args.archive)
    print("OFFICIAL_PINNED_LOADER_VERIFIED; no extraction or execution")
