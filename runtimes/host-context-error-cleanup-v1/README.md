# HostContextErrorCleanup-v1 — source snapshot

**Experimental, offline-validated candidate. No native runtime validation of this cleanup change yet.** It does not repair the unresolved remote-controller admission failure.

This isolated successor to HostContext-v1 latches fatal scheduler errors, disables further mod actions and attempts camera cleanup once through the existing owner-thread gate and `camera_tick`. The original error remains visible. Cleanup success requires actual ordered native restoration events; a successful Lua call is insufficient.

Native code, admission, HostContext discovery and ownership rules were not changed by that correction. The active-session graph is not a complete global inventory. Strict historical M2b remains 24/25 and is not acceptance of this candidate.

Lua is under `payload/`, C++ bridges under `native/` and `source/`, and Python supervision/policy code at this directory's root. The export omits DLLs and the deployment manifest. **Do not run install or launch scripts as though this were a ready package.**

Read [source/build boundaries](../../docs/SOURCE.md) and run offline tests from the repository root. Original frozen packages remain unchanged; export-only build-path adjustments are recorded in `SOURCE_EXPORT.json`.
