# Contributing

This repository currently contains documentation only. Runtime source, supported build instructions and an open-source license have not been published. Please do not infer that an installable mod exists here or upload a private development package to fill that gap.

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
- Do not claim source tests or CI are available when they are not published.
- Do not silently rewrite old acceptance results; original strict M2b remains 24/25.
- Keep heavy diagnostics out of eventual ordinary gameplay.

See [SECURITY.md](SECURITY.md) before sharing security-sensitive details. Future source contributions require an explicit project license and dependency review.
