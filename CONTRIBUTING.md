# Contributing

This repository contains experimental source snapshots and documentation under the preserved MIT license. A developer build procedure now produces complete local test packages, but those builds are not a validated playable release. Read [source boundaries and offline tests](docs/SOURCE.md). Do not upload a private development package to fill the missing binary/dependency gap.

## Useful contributions

- Clear documentation corrections with a source or a reproducible observation.
- Sanitized reports identifying the exact candidate, host/client role and action sequence.
- Small proposals that preserve native authentication, ownership checks and original-save protection.

Avoid broad rewrites, speculative camera fixes, authentication bypasses or claims that a newer candidate inherits every historical PASS.

## Reporting bugs

Use the bug-report template. Include the candidate name, game store/build if known, affected endpoint, reproduction steps, expected/observed behavior and how the session ended. Say which details are uncertain. Host and client clocks may differ; describe the observed order instead of assuming timestamps are synchronized.

**Do not attach raw evidence archives.** Remove Steam/account/lobby identifiers, join tickets, personal paths, tokens, process dumps and save data. Provide a short manually reviewed excerpt if necessary. Preserve original evidence privately without editing it. Do not upload game binaries, assets or proprietary SDK files.

A crash, a supervisor refusal, a timeout and a normal cancellation are different outcomes. Report the actual result when available; do not invent a root cause.

## Review boundaries

- Keep changes small and show what was actually tested.
- Label offline simulations separately from native and two-PC tests.
- Use the published offline test command and state its limited scope. The build tool also runs pure native policy tests; there is no multiplayer CI here.
- Do not silently rewrite old acceptance results; original strict M2b remains 24/25.
- Keep heavy diagnostics out of eventual ordinary gameplay.

See [SECURITY.md](SECURITY.md) before sharing security-sensitive details. Preserve the existing license/attribution and review dependencies for any contributed source.
