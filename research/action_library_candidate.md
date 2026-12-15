# Action library (v0.50.23)

The archive assembly planner keeps explicit model and graph membership
separate from unresolved runtime visibility. The Action library for the
resulting source rig records a versioned digest of actual channel bone names,
source identities and parents, source local matrices, baked rest frames,
axis convention and scale inheritance. Catalogue compatibility alone is
deliberately not used for baked reuse.

The library is reachable from File > Import and the animation browser.
It lists matching new Actions, rechecks the target on activation, binds the
single object slot explicitly, refuses scene-FPS mismatches and active
NLA/tweak mode, and offers optional playback-range fitting. Old Actions
without bake provenance are not assumed compatible. The source clip can be
reimported to add that provenance. No existing Actions are deleted or
rewritten. This is not a retargeter or native visibility implementation.

## Targeted acceptance, 2026-12-15

Blender 4.5.17 LTS (2f5ec98689b8), original Rayman realtime body and hair,
original clips:
- chr_rayman_p_hub_nrm_portal_enter_01.anim (58 samples)
- chr_rayman_p_hub_nrm_portal_exit_01.anim (59 samples)
- chr_rayman_p_hub_nrm_acting_coop_far_01.anim (120 samples, alternate hierarchy)

Restored the original archive index, parts 60/61/62/75, original model
fixtures and Blender binary from the user's library. Inherited LD_PRELOAD,
MALLOC_CONF, LD_LIBRARY_PATH and PYTHONPATH were removed from the subprocess
environment; Blender then started instead of exiting with SIGSEGV.

The native gate tests/blender_action_library_gate.py completed with exit 0
and ACTION LIBRARY NATIVE PASS. It registers the addon, imports assembled
Rayman, switches distinct Actions between disjoint timeline ranges, checks
explicit slot selection, independently imports an equivalent rig, compares
all source-control evaluated pose matrices at three frames (tolerance 1e-5),
rejects raw-axis mismatch, rejects unverified old Actions, imports the
actual alternate-hierarchy rig and rejects cross-hierarchy Action use in
both directions, rejects FPS and NLA conflicts without changing the active
Action or timeline, and verifies reuse after saving and reopening a .blend.
Earlier runs of the gate also passed. No game assets are committed.

The three standalone tests in test_action_identity.py passed. A source-only
catalogue scan of 20 real Rayman hub clips reproduced 13 direct, six
alternate, and one unavailable (part 64) results. A real 58-sample portal
clip baked into a finite 58 x 250 x 10 channel tensor at 24 FPS. Planned
precision frames, raw axes and alternate inheritance yielded different
identities. The modified runtime Python files used for native testing were
verified against the implementation commit's Git blob hashes.

Limitations: the whole historic standalone suite was not rerun in this
session; interactive modal UI acceptance, Windows testing, more characters
and original visibility evaluation are outstanding. These are targeted
native and pure-Python checks, not exhaustive character or UI acceptance.
