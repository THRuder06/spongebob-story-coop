# Attribution and dependency boundary

## Included source

The source snapshots and project helpers retain the MIT notice from their existing development packages: copyright 2026 cranebeaker and contributors. See the root [LICENSE](../LICENSE).

[Co-op Anything](https://github.com/cranebeaker/coop-anything) provides the project workflow/playbooks and shared helpers. The copied helper versions are identified by hashes in `SOURCE_EXPORT.json`; no claim is made that they are the current upstream versions.

## External, not redistributed

- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS), pinned v3.0.1 in the development baseline. Review its [tagged license](https://github.com/UE4SS-RE/RE-UE4SS/blob/v3.0.1/LICENSE) and dependency notices independently. No UE4SS binary, SDK or bundled dependency is included.
- Steam and Unreal Engine runtime libraries remain part of the legitimately installed game. No Steam/Unreal SDK headers or libraries are supplied by this export.
- Microsoft compiler/Windows SDK dependencies are not included or automatically installed.
- The game, SpongeBob characters and original assets remain owned by their respective rights holders. No game binaries, extracted assets or disassembly/dump archives are included.

Native source includes exact-build compatibility checks and derived constants. These do not make it portable to other builds or grant rights to distribute game content. A future binary distribution needs its own dependency/license and packaging review.
