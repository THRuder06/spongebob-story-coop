"""Build/packaging negatives and installer fixtures. No real game or account access."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
import zipfile

import build
import pe_image
import verify_loader

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "artifacts/build-test-fixtures"


def fixture():
    build.plain(FIXTURES).mkdir(parents=True, exist_ok=True)
    result = Path(tempfile.mkdtemp(dir=FIXTURES))
    assert result.resolve().is_relative_to(FIXTURES.resolve())
    return result  # Retain fixtures; no recursive cleanup of user-selected paths.


class BuildSafety(unittest.TestCase):
    def test_output_escape_and_existing_refused(self):
        base = fixture()
        with mock.patch.object(build, "ROOT", base):
            for bad in ("../x", "a/b", "a\\b", "", ".", ".."):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    build.new_output(bad)
            created = build.new_output("owned")
            (created / "evidence.txt").write_text("retain")
            with self.assertRaises(FileExistsError):
                build.new_output("owned")
            self.assertEqual((created / "evidence.txt").read_text(), "retain")

    def test_source_tamper_and_path_escape_refused(self):
        base = fixture()
        src = base / "runtimes/example"
        src.mkdir(parents=True)
        (src / "a.py").write_text("x=1\n")
        provenance = {"profiles": {"example": {"files": {"a.py": {"sha256": build.sha(src / "a.py")}}}}}
        with mock.patch.object(build, "ROOT", base):
            build.verify_sources("example", provenance)
            (src / "a.py").write_text("x=2\n")
            with self.assertRaises(ValueError):
                build.verify_sources("example", provenance)
            with self.assertRaises(ValueError):
                build.inside(src, "../../escape")

    def test_missing_extra_and_wrong_export_dll_refused(self):
        base = fixture()
        target = {"source": "a.cpp", "destination": "a.dll", "exports": ["expected"], "reference_text_sha256": "x"}
        with self.assertRaises(ValueError):
            build.verify_payload(base, [target])
        (base / "a.dll").write_bytes(b"fixture")
        with mock.patch.object(build, "inspect", return_value={"dll": True, "exports": ["wrong"]}):
            with self.assertRaises(ValueError):
                build.verify_payload(base, [target])
        (base / "extra.dll").write_bytes(b"fixture")
        with self.assertRaises(ValueError):
            build.verify_payload(base, [target])

    def test_disk_reserve_stops_before_command(self):
        base = fixture()
        with mock.patch.object(build.shutil, "disk_usage", return_value=argparse.Namespace(free=0)), mock.patch.object(build.subprocess, "run") as process:
            with self.assertRaises(ValueError):
                build.run(["never"], base, {}, base / "log.txt")
            process.assert_not_called()

    def test_implicit_compiler_options_rejected(self):
        with mock.patch.dict(os.environ, {"CL": "/DNDEBUG"}):
            with self.assertRaises(ValueError):
                build.toolchain(None, "cl.exe")

    def test_reparse_destination_refused(self):
        base = fixture()
        with mock.patch.object(Path, "is_junction", return_value=True):
            with self.assertRaises(ValueError):
                build.plain(base)

    def test_compile_failure_never_seals_manifest(self):
        base = fixture()
        src = base / "source"
        src.mkdir()
        (src / "a.cpp").write_text("fixture")
        (base / "LICENSE").write_text("fixture license")
        plan = {"targets": [{"source": "a.cpp", "destination": "payload/a.dll"}], "native_policy_tests": []}
        with mock.patch.object(build, "ROOT", base), mock.patch.object(build, "verify_sources", return_value=(src, {"a.cpp": {}})), mock.patch.object(build, "compile_one", side_effect=RuntimeError("compiler failed")):
            with self.assertRaises(RuntimeError):
                build.build_profile("example", plan, {}, base, Path("cl.exe"), {})
        self.assertFalse((base / "example/package/manifest.json").exists())
        self.assertTrue((base / "example/package/a.cpp").exists())

    def test_pe_and_loader_reject_arbitrary_file(self):
        p = fixture() / "bad.bin"
        p.write_bytes(b"not a PE")
        with self.assertRaises(ValueError):
            pe_image.inspect(p)
        with self.assertRaises(ValueError):
            verify_loader.verify(p)


class InstallerFixture(unittest.TestCase):
    """Actual installer code, toy files and in-memory test-only compatibility pins."""
    def test_install_verify_and_uninstall_preserve_originals(self):
        base = fixture()
        spec = importlib.util.spec_from_file_location("fixture_package", ROOT / "runtimes/minimal-v9-client/package.py")
        pkg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pkg)
        package = base / "package"
        package.mkdir()
        (package / "manifest.json").write_text(json.dumps({"files": {}}))
        game = base / "steamapps/common/toy-game"
        exe = game / pkg.REL
        exe.parent.mkdir(parents=True)
        image = bytearray(256)
        image[:2] = b"MZ"
        struct.pack_into("<I", image, 0x3c, 128)
        image[128:134] = b"PE\0\0d\x86"
        exe.write_bytes(image)  # Non-executable fixture, not game data.
        (game.parents[1] / "appmanifest_969990.acf").write_text('"appid" "969990" "buildid" "5916469"')
        userdata = base / "userdata"
        (userdata / "test-account/969990").mkdir(parents=True)
        (userdata / "test-account/969990/remotecache.vdf").write_bytes(b"test-cache")
        appdata = base / "profile"
        saved = appdata / "Pineapple/Saved/SaveGames"
        saved.mkdir(parents=True)
        (saved / "Fixture.sav").write_bytes(b"not-a-real-save")
        system = base / "windows/System32"
        system.mkdir(parents=True)
        for name in ("msvcp140.dll", "msvcp140_atomic_wait.dll", "vcruntime140.dll", "vcruntime140_1.dll", "ucrtbase.dll", "D3DCompiler_47.dll"):
            (system / name).write_bytes(b"not-loaded")
        loader = {"UE4SS.dll": b"toy-loader", "dwmapi.dll": b"toy-proxy"}
        archive = base / "toy.zip"
        def zip_write(padding):
            with zipfile.ZipFile(archive, "w") as z:
                for name, data in loader.items():
                    z.writestr(name, data)
                z.writestr("padding", b"x" * padding)
        zip_write(0)
        zip_write(5523402 - archive.stat().st_size)
        args = argparse.Namespace(game=game, workspace=base / "workspace", steam_userdata=userdata, ue4ss_zip=archive, existing_copy=None)
        original = {str(p): pkg.sha(p) for root in (game, userdata, appdata) for p in root.rglob("*") if p.is_file()}
        with mock.patch.object(pkg, "BASE", package), mock.patch.object(pkg, "EXE_HASH", pkg.sha(exe)), mock.patch.object(pkg, "ZIP_HASH", pkg.sha(archive)), mock.patch.object(pkg, "LOADER", {n: hashlib.sha256(b).hexdigest() for n, b in loader.items()}), mock.patch.dict(os.environ, {"LOCALAPPDATA": str(appdata), "SystemRoot": str(system.parent)}):
            pkg.install(args)
            config = pkg.load(args.workspace)
            self.assertTrue(pkg.validate(config))
            self.assertNotEqual(exe.stat().st_ino, (Path(config["dev"]) / pkg.REL).stat().st_ino)
            self.assertTrue(config["backup_hashes"])
            (args.workspace / "active.json").write_text("{}")
            with self.assertRaises(ValueError):
                pkg.uninstall(args)
            (args.workspace / "active.json").unlink()  # Only our synthetic marker.
            pkg.uninstall(args)
            self.assertTrue(Path(config["dev"]).is_dir())
            for path, digest in original.items():
                self.assertEqual(pkg.sha(path), digest)
            for rel, digest in config["backup_hashes"].items():
                self.assertEqual(pkg.sha(args.workspace / rel), digest)


if __name__ == "__main__":
    unittest.main()
