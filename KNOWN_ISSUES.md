# Known issues and limitations

This is an unfinished prototype. A fix or a passing result in one candidate does not automatically apply to other builds. See [validation status](docs/STATUS.md).

## Current blockers

| Area | Confirmed observation | Status / boundary |
|---|---|---|
| HostContext remote admission | A host stopped through its protective supervisor after `context_missing_or_duplicate_remote_controller`. Native lobby joining succeeded, but connected player admission did not. | Open. The rejected predicate was not captured: missing, invalid, excluded or duplicate-local controller remains unresolved. Do not label this an authenticated intruder or an engine crash. |
| Fatal-path camera cleanup | A serial scheduler error disabled the action that services camera restoration. Actual camera-hook restoration events were absent in the failed host evidence. | Separate HostContextErrorCleanup-v1 candidate passes offline checks; native runtime validation is pending. Disk restoration does not prove in-process hook restoration. |
| Frame pacing | Recurring gameplay-disrupting microstutters were observed in earlier runtime configurations. Expensive UObject discovery and development observers contribute overhead. | HostContext local results are encouraging, but a valid matched performance conclusion and successful new two-PC acceptance are still missing. Stuttering is not declared fixed. |
| Native lifecycle | Complete cleanup of engine-owned pending operations and callbacks is not proven. | Process-scoped draining remains the approved limitation; original strict M2b acceptance remains 24/25. |

## Input: P3, deferred

After **ESC → left click in the menu → ESC**, mouse capture can behave incorrectly: camera rotation becomes limited by the window edge or stops responding normally. This predates HostContext-v1.

**User-reported workaround:** click the left mouse button once after closing the menu. Its reliability has not been independently established. Regaining focus alone is not a confirmed repair. Camera/controller/Pawn ownership was valid in the passive investigation; the exact Viewport/Slate cause remains unknown. No speculative input-mode or focus patch is applied.

## Gameplay and compatibility

- Shared collectibles, Shiny Objects, doors, unlocks and campaign progression are not implemented.
- Cooperative map travel is not supported by current acceptance; stay within the documented test scene.
- Most campaign levels, bosses, character switching and story interactions are unvalidated.
- Sneaky Move animation synchronization was previously reported incorrect; resolution has not been confirmed.
- The test target is two players on separate Windows Steam installations. Four-player support and other platforms/builds are not validated.
- Leaving the host ends the session. Host migration is not implemented.

## Reporting a problem

State the exact candidate and whether the problem affected host or client. Distinguish observed behavior from a suspected cause. Do not post raw logs, tickets, account IDs, save files or crash dumps; follow [CONTRIBUTING.md](CONTRIBUTING.md).
