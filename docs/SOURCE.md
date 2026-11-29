# Source snapshots and development boundary

This repository includes **experimental source snapshots and a developer package builder**, not a validated playable release. The code is incomplete and exact-build-specific. Publishing it does not certify remote admission, resolve performance issues or start Developer Alpha. See [build/install instructions](BUILDING.md) or [Russian instructions](BUILDING.ru.md).

For step-by-step PowerShell instructions in Russian, see [RUNNING.ru.md](RUNNING.ru.md). It includes offline tests, CLI help, limitations of native build recipes and conditional supervised launch/cancel instructions for approved complete packages.

## Layout

| Path | Purpose |
|---|---|
| `runtimes/host-context-error-cleanup-v1/` | Latest isolated host cleanup candidate; offline validated, native runtime validation pending |
| `runtimes/minimal-v9-client/` | Preserved Minimal-v9 client source; this export does not rerun its historical tests |
| `*/payload/` | Lua scripts and loader configuration; native DLLs are intentionally absent |
| `*/native/` | Client/result observation, admission and lifecycle C++ source and policy tests |
| `*/source/` | Preserved host metadata, observer and (on the host) camera bridge source |
| `*/vendor/` | Included project helpers; original MIT notice retained |
| `*/tests/` | Python offline fixtures; no real game, Steam or native callback execution |
| `tools/test_offline.py` | Small runner for the exported Python tests |
| `SOURCE_EXPORT.json` | Original candidate manifest hashes, per-file source/export hashes, explicit transformations and exclusions |

Each profile retains its own relative structure. Do not mix host/client bridge versions or copy scripts into a working game installation. Some inherited modules and optional diagnostics are present for development review; file presence does not mean they run in the ordinary profile.

Export-only edits are limited to explicit SDK-root parameters in five build recipes and trailing-whitespace removal in three files. Per-file transformations are recorded in `SOURCE_EXPORT.json`; runtime logic is unchanged. Git attributes preserve snapshot bytes across checkout so source hashes remain meaningful. Frozen private packages are not edited.

## Offline checks

From the repository root, on Windows with an already installed **64-bit Python 3.12+**:

```powershell
py -B .\tools\test_offline.py
```

The runner performs Python syntax checks and fixture-based tests for supervision, session budgets, save/Steam-cache guards, recovery policy, phase conversion and host ticket policy. Filesystem fixtures are written under the ignored `runtimes/analysis/` directory, never into a real game or save location. The tests do not start the game, use a Steam account, install software, load the mod DLLs or validate multiplayer.

Lua and native C++ tests/source are also included where present in the snapshots. The command above does **not** execute them or claim complete candidate test coverage. The private historical cleanup harness and real-run evidence are not part of this export.

Export validation on Windows completed with **61 Python fixture tests passing**: 35 for the host snapshot and 26 for the client snapshot. Python syntax and exported-source hashes were checked. No native compilation, game launch, Steam session or new restoration evidence was produced.

## Native build status

The existing native build scripts are retained as development recipes. Their machine-specific SDK root has been replaced by a mandatory `-SdkRoot` parameter. The expected layout is explicitly visible in those scripts (`VC/bin`, `VC/include`, `SDK/include`, library directories). This is not a recommendation to use an arbitrary installed toolchain: ABI/toolchain equivalence and output reproducibility must be established separately.

The subsequent developer builder maps every deployment artifact explicitly in `tools/build_plan.json`. It compiled all eight DLL instances using the existing MSVC19.12.25835.0 toolchain, with matching reference exports and `.text` hashes, and ran seven pure native policy programs. This is not full-file DLL identity or native runtime validation. Do not assume that `source/host-observer/` is interchangeable with `native/`.

`tools/build.py` supplies the complete compile/test/package procedure, including fresh runtime manifests and the shared restoration auditor. The installer was exercised on synthetic files only; a new real-game installation/launch was not performed. Guarded runtime validation remains necessary, especially with another compiler/SDK. Do not create a manifest that omits missing binaries merely to satisfy package verification.

## Pinned development target

- Windows x64, Steam app `969990`, build `5916469`.
- Main executable SHA-256: `ca03a5125827258c96122215272526a03b57ffa49bfee6d3261c380f04748c48`.
- UE4SS v3.0.1; exact archive/loader pins are preserved in `package.py`.

These values identify the development target, not a compatibility promise for other builds. No game, Steam, Unreal SDK, UE4SS or compiler binaries are redistributed. Obtain dependencies only from their official sources after reviewing the required build procedure.

## Intentionally omitted

- All DLL/EXE files, game assets, saves, crash dumps, logs and system traces.
- Private tickets, account/lobby IDs, machine configuration and installation receipts.
- Runtime `manifest.json`, historical package manifests and private investigation notes.

`SOURCE_EXPORT.json` describes source provenance; it is **not** a deployable runtime manifest. The preserved launcher/package scripts refuse to operate as a complete installation directly from `runtimes/`. The builder produces separate complete `artifacts/<name>/<profile>/package/` directories with newly verified manifests. Their safeguards are not removed. Offline tests remain available without a deployment.

## Licensing

The exported development packages already carry the MIT notice retained in [LICENSE](../LICENSE). That existing notice is preserved, rather than inventing new ownership or stripping upstream attribution. See [third-party notices](THIRD_PARTY.md). The license does not grant rights to original game content or external dependencies.
