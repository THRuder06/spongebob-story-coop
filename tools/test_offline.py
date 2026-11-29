"""Run the exported Python fixture tests only. Never launch a game or native DLL."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("host-context-error-cleanup-v1", "minimal-v9-client")


def main():
    if os.name != "nt" or sys.version_info < (3, 12) or sys.maxsize < 2**32:
        print("Requires Windows and 64-bit Python 3.12+; no automatic installation.")
        return 2
    manifest = json.loads((ROOT / "SOURCE_EXPORT.json").read_text(encoding="utf-8"))
    for profile in PROFILES:
        directory = ROOT / "runtimes" / profile
        for name, record in manifest["profiles"][profile]["files"].items():
            path = (directory / name).resolve()
            if not path.is_relative_to(directory) or hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError(f"Source export mismatch: {profile}/{name}")
        for path in directory.rglob("*.py"):
            ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
        commands = [["-m", "unittest", "discover", "-s", "tests", "-v"],
                    ["-m", "unittest", "test_phase_capture", "-v"]]
        if profile == "host-context-error-cleanup-v1":
            commands.append(["-m", "unittest", "test_live_ticket", "-v"])
        for arguments in commands:
            print(f"OFFLINE {profile}: {' '.join(arguments)}", flush=True)
            result = subprocess.run([sys.executable, "-B", *arguments], cwd=directory,
                                    timeout=120, check=False)
            if result.returncode:
                return result.returncode
    print("PASS: exported Python fixture tests only; native/game/remote validation not run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
