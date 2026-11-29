# Validation status

Review: 2026-11-29. Historical runtime conclusions below are based on preserved development reports. A subsequent source-only export adds code and offline tests; it does not add new game or multiplayer evidence. See [source scope](SOURCE.md).

## Evidence boundaries

| Configuration / milestone | Evidence available | What it does not establish |
|---|---|---|
| Historical M2a / M2b | Real two-PC native Steam sessions, independent ownership/movement/cameras, client-first disconnect and verified R2 same-host reconnect | Complete campaign synchronization or correctness of later candidates |
| Historical five-phase acceptance | Baseline, host movement, client movement, host camera and client camera validated on both endpoints | Completion of every M2b lifecycle requirement |
| Original strict M2b acceptance | **24/25**; process-scoped lifecycle limitations accepted for development | Complete engine-owned native resource cleanup, public release readiness |
| Minimal-v9 / host-core | Preserved functional baselines with known discovery/performance costs | Equivalent performance between the client and host paths |
| HostContext-v1 | Local functional/smoothness observations; separate two-PC attempts preserved | Successful new remote admission or strict matched A/B performance improvement |
| HostContextErrorCleanup-v1 | Offline Lua error-path and negative checks, restoration-event gate checks, inherited supervision/budget checks | Actual camera-hook restoration in a run of this candidate; a fix for the remote-controller rejection |
| Developer source build | All 8 native artifact instances compiled; reference exports and code sections matched with the available compiler; 7 native policy programs, 61 Python fixtures and 9 build/installer-fixture tests passed | A new real-game installation, successful new remote admission, other-toolchain equivalence or release readiness |

Detailed development evidence includes private identities and system data and is not published. Historical runtime results are maintainer summaries, not independently reproducible public test artifacts. The exported offline tests are available separately and do not reproduce those runtime results. Missing or failed results remain missing or failed.

## Latest HostContext failure analysis

The first host attempt ended with exit code 0 after the tester closed its window. Client evidence for that attempt is incomplete.

The second host attempt ended with exit code 0 after a protective supervisor shutdown triggered by `context_missing_or_duplicate_remote_controller`. Lobby membership and a native JoinLobby success were observed; connected client ownership was not established. This is a confirmed guarded shutdown, not evidence of a new native engine crash. The rejected controller's exact state is still unknown.

Both host runs lack actual camera-hook restoration receipts. The audited client deployment was restored, with no reported protected-file changes. File restoration and in-process native restoration are different checks.

## Candidate-specific safety scope

HostContext uses an active-session graph rather than claiming continuous discovery of all unrelated global UObjects. Authentication, ownership, local-player and critical-action guards must remain fail-closed. Its changed scope requires separate remote/reconnect validation.

The error-cleanup candidate changes only fatal cleanup reachability: stop mod actions, attempt camera cleanup once through the existing native owner-thread gate, preserve the original failure, and require native restoration events. Offline success does not prove this native action will succeed at runtime.

## Acceptance language

- **Observed / tested:** only the stated build, scene, inputs and evidence.
- **Offline pass:** simulated boundaries or file/source checks, not a live multiplayer result.
- **Unknown / incomplete:** missing evidence; never converted to PASS by assumption.
- **Process-scoped:** some admitted native operations remain draining until process exit. This is not proof of zero pending callbacks.

Developer Alpha and M2c remain blocked. See [known issues](../KNOWN_ISSUES.md) and [roadmap](../ROADMAP.md).
