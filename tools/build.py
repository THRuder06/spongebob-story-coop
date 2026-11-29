"""Build isolated developer packages; no download, game launch or original-file access."""
import argparse
import ast
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid

from pe_image import inspect

ROOT = Path(__file__).resolve().parents[1]
PROFILES = ("host-context-error-cleanup-v1", "minimal-v9-client")
RESERVE = 2 * 1024**3


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def plain(path):
    path = Path(path).absolute()
    for item in (path, *path.parents):
        if item.is_symlink() or item.is_junction():
            raise ValueError("Linked build path refused")
    return path.resolve()


def inside(base, relative):
    path = plain(base / relative)
    if path == base or not path.is_relative_to(base):
        raise ValueError("Path escapes build scope")
    return path


def new_output(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", name):
        raise ValueError("Use a simple new build name, not a path")
    base = plain(ROOT / "artifacts")
    base.mkdir(exist_ok=True)
    target = inside(base, name)
    target.mkdir(exist_ok=False)
    return target


def write(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def verify_sources(profile, provenance):
    source = plain(ROOT / "runtimes" / profile)
    records = provenance["profiles"][profile]["files"]
    for name, record in records.items():
        path = inside(source, name)
        if sha(path) != record["sha256"]:
            raise ValueError("Source export mismatch: " + profile + "/" + name)
        if path.suffix == ".py":
            ast.parse(path.read_text(encoding="utf-8-sig"), filename=name)
    return source, records


def toolchain(sdk_root, compiler):
    env = os.environ.copy()
    # Prevent implicit CL/LINK switches from disabling tests or injecting outputs.
    for key in ("CL", "_CL_", "LINK", "_LINK_"):
        if env.get(key):
            raise ValueError("Unset implicit compiler options: " + key)
    if sdk_root:
        if compiler != "cl.exe":
            raise ValueError("Choose SDK layout OR explicit compiler")
        sdk = plain(sdk_root)
        includes = [sdk / p for p in ("VC/include", "SDK/include/ucrt", "SDK/include/shared", "SDK/include/um")]
        libs = [sdk / "VC/lib", sdk / "SDK/lib"]
        if not all(p.is_dir() for p in includes + libs):
            raise ValueError("Incomplete legacy SDK layout")
        exe = sdk / "VC/bin/cl.exe"
        env["INCLUDE"] = ";".join(map(str, includes))
        env["LIB"] = ";".join(map(str, libs))
        env["PATH"] = str(exe.parent) + os.pathsep + env.get("PATH", "")
    else:
        found = shutil.which(compiler)
        if not found or not env.get("INCLUDE") or not env.get("LIB"):
            raise ValueError("Use an initialized x64 MSVC developer shell, or --sdk-root")
        exe = Path(found)
    exe = plain(exe)
    if not exe.is_file() or exe.name.lower() != "cl.exe":
        raise ValueError("Microsoft cl.exe required")
    return exe, env


def run(command, cwd, env, log, timeout=120):
    if shutil.disk_usage(cwd).free < RESERVE:
        raise ValueError("Need 2 GiB free-space reserve")
    with log.open("xb") as output:
        result = subprocess.run(command, cwd=cwd, env=env, stdout=output,
                                stderr=subprocess.STDOUT, timeout=timeout, check=False)
    if result.returncode:
        raise RuntimeError("Command failed; retained log: " + str(log))


def compile_one(compiler, env, source, folder, filename, dll):
    folder.mkdir(exist_ok=False)
    output = folder / filename
    command = [str(compiler), "/nologo", "/MT", "/O2", "/EHsc", "/W4", "/WX"]
    if dll:
        command.append("/LD")
    command += [str(source), "/Fe:" + str(output), "/Fo:" + str(folder / "target.obj"),
                "/link", "/MACHINE:X64", "kernel32.lib"]
    run(command, folder, env, folder / "compile.private.log")
    metadata = inspect(output)
    if metadata["dll"] != dll:
        raise ValueError("Wrong PE artifact kind")
    return output, metadata


def verify_payload(package, targets):
    expected = {x["destination"] for x in targets}
    actual = {p.relative_to(package).as_posix() for p in package.rglob("*.dll")}
    if actual != expected:
        raise ValueError("Missing or unexpected native payload")
    receipts = {}
    for item in targets:
        path = inside(package, item["destination"])
        metadata = inspect(path)
        if not metadata["dll"] or metadata["exports"] != item["exports"]:
            raise ValueError("Native export contract mismatch: " + item["destination"])
        receipts[item["destination"]] = {**metadata, "sha256": sha(path),
            "historical_text_matches": metadata["text_sha256"] == item["reference_text_sha256"]}
    return receipts


def build_profile(profile, plan, provenance, output, compiler, env):
    source, records = verify_sources(profile, provenance)
    folder = output / profile
    folder.mkdir()
    package = folder / "package"
    package.mkdir()
    native = folder / "native-build"
    native.mkdir()
    for relative in records:
        target = inside(package, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(inside(source, relative), target)
    shutil.copyfile(ROOT / "LICENSE", package / "LICENSE")
    # The existing auditor is profile-neutral; add its verified client copy to
    # the host package without changing either frozen runtime snapshot.
    added_utilities = {}
    if profile == "host-context-error-cleanup-v1":
        audit_source, audit_records = verify_sources("minimal-v9-client", provenance)
        audit = audit_source / "audit_workspace.py"
        shutil.copyfile(audit, package / "audit_workspace.py")
        added_utilities["audit_workspace.py"] = audit_records["audit_workspace.py"]["sha256"]
    # Build all preserved artifacts, including inherited inactive host/client paths.
    for index, target in enumerate(plan["targets"]):
        binary, _ = compile_one(compiler, env, inside(package, target["source"]),
                                native / ("dll-" + str(index)), Path(target["destination"]).name, True)
        destination = inside(package, target["destination"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(binary, destination)
    for index, name in enumerate(plan["native_policy_tests"]):
        binary, _ = compile_one(compiler, env, inside(package, name),
                                native / ("test-" + str(index)), "policy-test.exe", False)
        # Reviewed pure-policy executables only; no DLL load or game-process access.
        run([str(binary)], binary.parent, env, binary.parent / "test.private.log", 30)
    receipt = {"schema": "storycoop-source-build-v1", "profile": profile,
               "source_manifest_sha256": sha(ROOT / "SOURCE_EXPORT.json"),
               "build_plan_sha256": sha(ROOT / "tools/build_plan.json"),
               "builder_sha256": sha(ROOT / "tools/build.py"),
               "pe_inspector_sha256": sha(ROOT / "tools/pe_image.py"),
               "compiler_sha256": sha(compiler), "native_runtime_validated": False,
               "added_verified_utilities": added_utilities,
               "native_policy_tests_passed": len(plan["native_policy_tests"]),
               "native": verify_payload(package, plan["targets"])}
    write(package / "build-receipt.json", receipt)
    (package / "BUILD_WARNING.txt").write_text(
        "UNFINISHED DEVELOPER PROTOTYPE. Local source build, NOT historical binary certification.\n"
        "Native runtime/remote validation pending. No game, loader or private evidence bundled.\n"
        "Use package.py install in a separate workspace; never deploy into the Steam original.\n"
        "Read the repository docs/BUILDING.ru.md. No campaign travel support.\n", encoding="utf-8")
    hashes = {p.relative_to(package).as_posix(): sha(p) for p in sorted(package.rglob("*")) if p.is_file()}
    write(package / "manifest.json", {"schema": "storycoop-package-v1", "game_build": "5916469", "files": hashes})
    # Exercise the original package validator, with no installation or game access.
    run([sys.executable, "-B", "-c", "import package; package.verify_package(); print('PACKAGE_HASHES_OK')"],
        package, env, folder / "package-check.private.log", 30)
    return {"profile": profile, "manifest_sha256": sha(package / "manifest.json"),
            "files": len(hashes), "native_policy_tests_passed": receipt["native_policy_tests_passed"],
            "historical_text_matches": all(x["historical_text_matches"] for x in receipt["native"].values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=(*PROFILES, "both"), default="both")
    parser.add_argument("--name", default="build-" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8])
    parser.add_argument("--sdk-root", type=Path, help="Optional legacy VC/SDK layout; no download")
    parser.add_argument("--compiler", default="cl.exe", help="MSVC cl.exe in an initialized x64 developer shell")
    args = parser.parse_args()
    if os.name != "nt" or sys.version_info < (3, 12) or sys.maxsize < 2**32:
        parser.error("Requires Windows, 64-bit Python 3.12+")
    output = None
    try:
        plan = json.loads((ROOT / "tools/build_plan.json").read_text())
        provenance = json.loads((ROOT / "SOURCE_EXPORT.json").read_text())
        compiler, env = toolchain(args.sdk_root, args.compiler)
        profiles = PROFILES if args.profile == "both" else (args.profile,)
        for profile in profiles:
            verify_sources(profile, provenance)
        output = new_output(args.name)
        temp = output / "temp"
        temp.mkdir()
        env["TEMP"] = env["TMP"] = str(temp)
        run([sys.executable, "-B", str(ROOT / "tools/test_offline.py")], ROOT, env, output / "python-tests.private.log")
        run([sys.executable, "-B", str(ROOT / "tools/test_build.py"), "-v"], ROOT, env, output / "build-tests.private.log")
        results = [build_profile(p, plan["profiles"][p], provenance, output, compiler, env) for p in profiles]
        write(output / "BUILD_SUCCESS.json", {"pass": True, "scope": "BUILD_AND_OFFLINE_TESTS_ONLY", "packages": results})
        print(json.dumps({"output": str(output), "packages": results, "game_launched": False}, indent=2))
        return 0
    except Exception as exc:
        if output is not None:
            write(output / "BUILD_FAILED.private.json", {"pass": False, "error": str(exc), "retry": False})
        print("BUILD FAILED: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
