# Architecture overview

## Existing approach

- Unreal Engine 4 Windows Steam game; UE4SS v3.0.1 is the pinned loader in the preserved development configurations.
- Native listen-server model: the host is also a player, and the remote client runs a separate game process on another PC.
- Reuse native Steam lobby/session behavior, SteamNetDriver, replication and RPC facilities where usable. No custom transport, split-screen or additional LocalPlayers.
- Exact-target joining binds the intended lobby and host identity; genuine Steam authentication remains required.
- CameraOwnerScopeFix, MenuInputFix and Reconnect Guard v2 have historical validation. Their behavior must be preserved and rechecked when surrounding runtime contracts change.

## Runtime and diagnostics

Earlier runtime paths use complete fresh discovery of relevant GameEngine and PlayerController objects. Repeated global UObject discovery and heavy observers have measurable cost.

HostContext-v1 is a separate experiment using the active session's object relationships for frequent checks and validating context at critical actions. **It does not provide complete global inventory.** It must reject uncertain ownership and must not let unverified objects perform sensitive actions. Its first two-PC acceptance did not pass.

Frozen baselines remain intact. Heavy diagnostics, profiling and detailed timing belong in separate development configurations, not normal player gameplay. Fewer scans alone are not a performance acceptance result.

## Supervision and lifecycle

Development uses an isolated game copy, backups, original/save-file guards, bounded sessions and deployment restoration. Native hook restoration requires actual native events. File restoration alone is insufficient.

Positive-admission draining remains process-scoped. Complete cleanup of engine-owned callbacks and session resources is unproven. The current one-shot fatal camera cleanup candidate does not change this contract or repair the unresolved remote-controller admission check.

## Future campaign authority

Host-authoritative progression, shared world state and separate cooperative saves are intended future design. They are not implemented by merely opening a story map as a listen server. Campaign synchronization, level travel and boss compatibility require their own implementation and acceptance.
