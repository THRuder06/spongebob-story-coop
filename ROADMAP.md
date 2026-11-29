# Roadmap

No release dates or feature guarantees. This is a development plan, not a list of available functionality.

## Immediate work: M2b

1. Validate the isolated HostContextErrorCleanup-v1 error-path camera restoration candidate. Offline tests passed; a native runtime test is still required. Preserve the original protective failure and require actual restoration events.
2. Determine the specific rejected remote-controller state before changing HostContext admission behavior. Do not weaken authentication or ownership checks to make a test pass.
3. Revalidate HostContext on two PCs: admission, independent ownership/input/cameras, menu behavior, client-first disconnect and then controlled reconnect. Its active-session graph is not a complete global UObject inventory.
4. Evaluate gameplay smoothness with comparable objective evidence and separate manual feedback. Do not hide stalls with artificial delays, or retain heavy diagnostic observers in normal gameplay.
5. Review candidate-specific acceptance before preparing any Developer / Tester Alpha.

The historical M2b strict result remains **24/25**, with an explicitly accepted process-scoped lifecycle limitation. Neither a process exit nor a restored deployment proves complete engine-owned callback cleanup. Historical reconnect and five-phase acceptance results remain valid for their tested builds; newer candidates need their own relevant validation.

## Later milestones — not started or release-ready

| Stage | Intended scope | Current status |
|---|---|---|
| M1 / M2a | Build research, protected test environment and native story hosting | Established experimental foundation |
| M2b | Two-player session, ownership, stability and lifecycle validation | Historical limited acceptance; current candidate work incomplete |
| M2c | Shared campaign state, collectibles, currency and unlocks | Blocked pending current acceptance review |
| M3 | Team-wide level transitions | Future work |
| M4 | Broader gameplay and character synchronization | Future work |
| M5 | Cooperative saves and campaign progression | Future work |
| M6 | Broader compatibility, stability and optimization | Future work |
| M7 | Installation, usability and distribution | Future work |

## Gameplay direction

Target and recommend two players. Prefer host-authoritative cooperative progression separate from single-player saves, shared Shiny Objects by default, and team-wide host-validated travel. These are design goals, not implemented guarantees. Spawn policy, individual checkpoints, difficulty scaling and broader boss behavior still require technical decisions and testing. Experimental four-player support is not a commitment.

## Distribution gates

1. Review functional and performance acceptance for the actual runtime candidate.
2. Prepare a minimal Developer / Tester Alpha with reversible installation and developer diagnostics kept separate.
3. Consider public alpha only after basic campaign synchronization, beta after broader compatibility, and stable release after reliable two-player campaign support.

An initial source-only export with the existing MIT notice is available; the developer build tool compiles and packages both profiles offline. Native game validation of those new packages remains pending. Any release requires a separate reviewed package. Publishing source does not release a playable build or authorize M2c development.
