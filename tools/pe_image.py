"""File-only bounded PE inspection. Never loads or executes a DLL."""
import hashlib
import struct
from pathlib import Path


def inspect(path):
    path = Path(path)
    if not 256 <= path.stat().st_size <= 32 * 1024 * 1024:
        raise ValueError("Unexpected PE file size")
    data = path.read_bytes()

    def unpack(fmt, offset):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError("Truncated PE")
        return struct.unpack_from(fmt, data, offset)

    if data[:2] != b"MZ":
        raise ValueError("Missing MZ")
    pe = unpack("<I", 60)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("Missing PE signature")
    machine, count = unpack("<HH", pe + 4)
    optional_size, characteristics = unpack("<HH", pe + 20)
    optional = pe + 24
    if machine != 0x8664 or unpack("<H", optional)[0] != 0x20B:
        raise ValueError("Requires AMD64 PE32+")
    if not 1 <= count <= 64 or optional_size < 128:
        raise ValueError("Invalid PE headers")
    sections = []
    for i in range(count):
        pos = optional + optional_size + 40 * i
        name, virtual_size, rva, raw_size, offset = unpack("<8sIIII", pos)
        if offset + raw_size > len(data):
            raise ValueError("Section outside file")
        sections.append((name.rstrip(b"\0"), virtual_size, rva, raw_size, offset))

    def at(rva, size=1):
        for _, _, base, raw_size, offset in sections:
            if base <= rva and rva + size <= base + raw_size:
                return offset + rva - base
        raise ValueError("RVA outside raw sections")

    def string(rva):
        chars = bytearray()
        for i in range(256):
            value = data[at(rva + i)]
            if not value:
                return chars.decode("ascii")
            chars.append(value)
        raise ValueError("Unbounded PE string")

    export_rva, _ = unpack("<II", optional + 112)
    exports = []
    if export_rva:
        entry = at(export_rva, 40)
        names = unpack("<I", entry + 24)[0]
        table = unpack("<I", entry + 32)[0]
        if names > 4096:
            raise ValueError("Too many exports")
        for i in range(names):
            exports.append(string(unpack("<I", at(table + i * 4, 4))[0]))
    if len(exports) != len(set(exports)):
        raise ValueError("Duplicate exports")
    text = [s for s in sections if s[0] == b".text"]
    if len(text) != 1 or text[0][1] > text[0][3]:
        raise ValueError("Missing or invalid code section")
    _, size, _, _, offset = text[0]
    return {"machine": "AMD64", "dll": bool(characteristics & 0x2000),
            "exports": sorted(exports), "text_size": size,
            "text_sha256": hashlib.sha256(data[offset:offset + size]).hexdigest()}
