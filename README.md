# SpongeBob Story Co-op

An experimental online co-op mod for **SpongeBob SquarePants: Battle for Bikini Bottom – Rehydrated (2020)**.

The project aims to bring online co-op to the original single-player campaign using the game's existing Unreal Engine 4 and Steam networking systems.

**Work in progress.** Full campaign co-op is not yet supported. This is a spare-time project with no fixed release schedule.

## Status

Two players can currently connect to the same story session on separate PCs through Steam.

Working features:

- Two independently controlled players.
- Separate player cameras.
- Movement and basic actions.
- Client disconnection without shutting down the host.
- Reconnecting to the same running host.

Shared campaign progression, collectibles, and level transitions are not yet implemented.

## How it works

One player hosts the story session, while the other joins through Steam.

The host owns the game world, and each player has their own PlayerController, Pawn, and camera.

Current development focuses on networking stability. The next major step is synchronizing campaign state.

## Known issues

- Sneaky Move animations are not correctly displayed for the other player.
- Development diagnostics can cause noticeable stuttering.
- Most campaign levels have not yet been tested with two players.

See [ROADMAP.md](ROADMAP.md) and [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for development progress.

## Credits

Developed using the research workflow and tools from [Co-op Anything](https://github.com/cranebeaker/coop-anything) by cranebeaker and contributors.

Uses [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) for Unreal Engine modding.

## License

Source code licensing will be finalized before the first public distribution.

No original game files are distributed with this project.
