# SpongeBob Story Co-op

Experimental online story co-op for **SpongeBob SquarePants: Battle for Bikini Bottom – Rehydrated (2020)**.

> **EARLY, UNFINISHED PROTOTYPE — NOT A PLAYABLE RELEASE.**
> Full campaign co-op is not implemented. Connection failures, stuttering, input bugs and incomplete cleanup remain under investigation. This repository contains experimental source snapshots and documentation, not an installable mod or a verified reproducible build. No Developer Alpha is ready.

[Русское описание](README.ru.md) · [Source and offline tests](docs/SOURCE.md) · [Validation status](docs/STATUS.md) · [Known issues](KNOWN_ISSUES.md) · [Roadmap](ROADMAP.md)

Russian-speaking developers: **[script execution and supervised shutdown guide](docs/RUNNING.ru.md)**. The guide separates commands available in this source checkout from game-launch commands that require a complete, separately validated test package.

## What we are building

Two players on **two separate Windows PCs**, each with their own game instance, input, character and camera. One player runs an authoritative listen server; the other joins through the game's native Steam session and Unreal Engine networking systems.

The intended result is online story co-op with host-authoritative progression and separate cooperative saves. It is **not split-screen**, streaming or Parsec. Each participant needs their own legitimately licensed Steam copy and account.

## What has actually been tested

Earlier development builds demonstrated the following in controlled two-PC sessions, primarily in **SpongeBobHouse**:

- Native Steam Host/Join and authenticated player identities.
- Independent movement, cameras and player ownership.
- Client-first disconnect while the host remains operational.
- Reconnection to the same running host in the verified R2 configuration.

**These are historical, build-specific results. They do not certify every newer candidate.** The newer HostContext-v1 experiment has promising local smoothness observations, but its two-PC acceptance is incomplete: a remote-controller check stopped the host before admission completed. A separate error-cleanup candidate has passed offline tests only.

The original strict M2b result remains **24/25**. Complete engine-owned native cleanup is unproven; the accepted development scope retains process-scoped draining. See [validation status](docs/STATUS.md) for what this means.

## What is not ready

- Shared campaign progression, collectibles, currency, unlocks and cooperative saves.
- Reliable team-wide map travel and broad campaign or boss compatibility.
- A proven fix for recurring microstutters across both endpoints.
- General player installation, a release candidate or a supported public build.

Do not treat a successful connection in one room as a playable cooperative campaign.

## Download and installation

**There is no supported installation procedure in this repository yet.** Lua, C++ and Python source for the host cleanup candidate and Minimal-v9 client is available under [runtimes/](runtimes/). Game files, UE4SS binaries, mod binaries and deployable package manifests are intentionally omitted. Cloning it does not install the mod.

Read [source layout, offline test commands and build limitations](docs/SOURCE.md) before using the code. Native compilation and end-to-end packaging from this export have not been validated.

Private development tests use a separate game copy, backed-up saves, original-file guards and supervised shutdown. Ordinary gameplay should not include heavy development observers or profilers. Any future tester package must document its exact supported game build, dependencies, hashes, installation and removal steps before use.

## Development direction

The immediate priority is safe error-path cleanup and HostContext remote-player validation, followed by controlled functional and smoothness checks. Campaign synchronization and Developer Alpha remain blocked. There is no release date; planned features are not promises.

See [ROADMAP.md](ROADMAP.md) and the [architecture overview](docs/ARCHITECTURE.md). For reports, read [CONTRIBUTING.md](CONTRIBUTING.md) first: **do not upload raw private evidence, saves, Steam identities or crash dumps.**

## Credits and legal notice

- [Co-op Anything](https://github.com/cranebeaker/coop-anything), by cranebeaker and contributors, provides the research workflow and playbooks.
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) provides Unreal Engine modding facilities; current development uses the pinned v3.0.1 loader.

This is an unofficial fan project, not affiliated with or endorsed by the game's developers, publishers or rights holders. SpongeBob and the original game remain the property of their respective owners. No original game assets are distributed here.

The exported packages' existing [MIT license](LICENSE) and attribution are retained. See [third-party notices](docs/THIRD_PARTY.md). This does not license the game, its assets or external dependencies; any future binary distribution needs a separate review.
