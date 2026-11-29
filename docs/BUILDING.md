# Build and install a developer prototype

**Unfinished prototype, not Developer Alpha.** This procedure builds complete local test packages from source without game assets or private evidence. It does not certify gameplay, remote admission or performance. HostContext's remote-controller rejection remains unresolved.

[Русская пошаговая инструкция](BUILDING.ru.md) · [Runtime commands](RUNNING.ru.md) · [Known issues](../KNOWN_ISSUES.md)

## Requirements

- Windows x64 and 64-bit Python 3.12+.
- For running UE4SS, the x64 Visual C++ runtime must already be available; see [Microsoft's official Redistributable guidance](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist?view=msvc-170). The existing installer requires `msvcp140.dll`, `msvcp140_atomic_wait.dll`, `vcruntime140.dll`, `vcruntime140_1.dll`, `ucrtbase.dll` and `D3DCompiler_47.dll` in Windows System32. It refuses missing dependencies rather than installing them. Building the bridges with `/MT` does not remove the loader's runtime requirements; never obtain individual DLLs from unofficial download sites.
- An existing compatible Microsoft C++ compiler and Windows SDK. Use an initialized **x64 Native Tools** shell for standard MSVC installations. See [Microsoft's command-line toolchain guide](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line?view=msvc-170). Nothing is installed automatically.
- At least 2 GiB free-space reserve during building; installing a test copy needs the game's full size plus backup/log space.
- To run: a legitimate Steam installation of app `969990`, build `5916469`, and the executable hash pinned in `package.py`. Other game builds are rejected.
- Separately obtain the **regular `UE4SS_v3.0.1.zip`**, not zDEV, from the [official release](https://github.com/UE4SS-RE/RE-UE4SS/releases/tag/v3.0.1). No game SDK, Epic account or UE4SS C++ SDK is needed to compile these existing plain-C-export bridges. They are not UE4SS C++ plugin subclasses.

## Build

From an initialized x64 MSVC developer shell, at the repository root:

```powershell
py -3 -B .\tools\build.py --profile both --name dev-build-01
```

Use `--profile host-context-error-cleanup-v1` or `--profile minimal-v9-client` for one endpoint. `--name` must be new; existing output is never overwritten or deleted. Build outputs stay under `artifacts/<name>/`.

For the previously used legacy SDK layout only, an explicit alternative is:

```powershell
$SdkRoot = Read-Host 'Path to the existing compatible VC/SDK layout'
py -3 -B .\tools\build.py --profile both --name dev-legacy-01 --sdk-root $SdkRoot
```

`--sdk-root` expects `VC/bin/cl.exe`, `VC/include`, `SDK/include/{ucrt,shared,um}`, `VC/lib` and `SDK/lib`. It is not a downloader and should not point to an arbitrary Visual Studio directory. The compiler environment/TEMP changes are child-process-only. Implicit `CL`, `_CL_`, `LINK` and `_LINK_` options are rejected.

The builder checks source hashes, runs Python fixture tests, compiles the complete mapped DLL set, runs the reviewed native policy executables, verifies AMD64/export contracts and creates a fresh runtime manifest. It uses `/MT /O2 /EHsc /W4 /WX`, `/LD` for DLLs and `/MACHINE:X64`; no assertion-disabling build flag is supplied. It never executes a mod DLL or starts Steam/the game.

On success:

```text
artifacts/<name>/BUILD_SUCCESS.json
artifacts/<name>/host-context-error-cleanup-v1/package/
artifacts/<name>/minimal-v9-client/package/
```

Each `package/` has the needed mod-owned DLLs, Lua, scripts, license, `build-receipt.json` and `manifest.json`. Loader/game files are absent. Only the package directories are candidates for private transfer; build logs elsewhere can contain local paths. No GitHub release or binary upload is performed.

A failure preserves logs/partial output and does not create a successful receipt. Never use a partial package. Do not rename `BUILD_FAILED.private.json`, invent a manifest or omit a failed target.

## What was verified

The available MSVC **19.12.25835.0** legacy layout compiled all 8 artifact instances. Export sets and `.text` section hashes matched the preserved reference DLLs. This is not full-file binary identity or native runtime proof. Seven pure native policy programs, 61 Python fixture tests and 9 build/installer-fixture tests passed. Installation tests used toy files and test-only injected compatibility pins; no real game installation was copied or launched.

Other MSVC/SDK versions can produce different code. The build receipt reports `historical_text_matches` separately and never turns compilation into runtime acceptance. A different toolchain needs guarded runtime validation before its build can inherit any functional claim. The build system does not change the frozen source snapshots or weaken game/ownership checks.

## Verify the loader, then install

Verify a manually downloaded archive without extracting or executing it:

```powershell
$LoaderZip = Read-Host 'Path to official UE4SS_v3.0.1.zip'
py -3 -B .\tools\verify_loader.py $LoaderZip
if ($LASTEXITCODE -ne 0) { throw 'Loader verification failed' }
```

Expected size: **5,523,402 bytes**. SHA-256:
`4b47d4bceddd2f561a4e395bfa00924ccfc945af576a2d0c613e6537846c57ec`.
The verifier also checks ZIP CRC and the two pinned loader members. Do not update pins to accept a different archive.

Before installing, close the game, keep existing saves backed up, and choose a **new, separate workspace** outside the original game and Steam userdata directories. The installer makes its own verified backups and a real game copy, not hardlinks. It does not change Steam Cloud; disable it manually for the agreed test. A shared Windows profile plus guarded path overrides is not a complete OS sandbox.

From the built endpoint's `package/` directory:

```powershell
$Game = Read-Host 'Original Steam game directory (read-only source)'
$Workspace = Read-Host 'New separate test workspace'
$SteamUserdata = Read-Host 'Steam userdata root, containing account subdirectories'
$LoaderZip = Read-Host 'Verified official UE4SS archive path'
py -3 -B .\package.py install --game $Game --workspace $Workspace --steam-userdata $SteamUserdata --ue4ss-zip $LoaderZip
if ($LASTEXITCODE -ne 0) { throw 'Install failed; preserve partial state for review' }
py -3 -B .\package.py verify --workspace $Workspace
if ($LASTEXITCODE -ne 0) { throw 'Verification failed; do not launch' }
```

Do not select the game directory as the workspace. Avoid `--existing-copy` unless adopting an explicitly audited development copy. Use the Steam **userdata root**, not one account's app directory, so all relevant account app directories are protected.

## Launch, stop, audit and remove

Use the [detailed runtime guide](RUNNING.ru.md) with the built package and its verified workspace. It contains explicit host/client commands, target identity/ticket handling and `cancel.py`. HostContextErrorCleanup-v1 is host-only and requires `--allow-active-session-scope`; its changed observation scope and current remote failure must be understood. Do not silently treat it as the historically passing R2 host.

Both newly built packages include the existing profile-neutral `audit_workspace.py`; the host copy's provenance is recorded in its build receipt. After supervised shutdown, inspect process results, protected-file differences and native restoration receipts, then run:

```powershell
$Run = Read-Host 'Exact completed run directory'
py -3 -B .\audit_workspace.py --workspace $Workspace --run $Run
```

Use `cancel.py` to stop an active run first. To remove the owned loader cache after a clean shutdown:

```powershell
py -3 -B .\package.py uninstall --workspace $Workspace
```

Uninstall deliberately retains the copied game, backups and run evidence. It does not restore original saves or erase an unclean marker. Stop and investigate any original-file change or incomplete restoration before another launch. Full native cleanup remains unproven: original strict M2b **24/25**, process-scoped draining unchanged.
