# Action library candidate (post-v0.50.22)

The archive assembly planner already keeps explicit model and graph membership
separate from unresolved runtime visibility. The next integration step is an
Action library for the resulting source rig. New Actions carry a versioned
digest of actual channel bone names, source identities and parents, source
local matrices, baked rest frames, axis convention and scale inheritance.
Catalogue compatibility alone is deliberately not used for baked reuse.

The library is reachable from File > Import and the animation browser.
It lists matching new Actions, rechecks the target on activation, binds the
single object slot explicitly, refuses scene-FPS mismatches and active
NLA/tweak mode, and offers optional playback-range fitting. Old Actions
without bake provenance are not assumed compatible. The source clip can be
reimported to add that provenance. No existing Actions are deleted or
rewritten. This is not a retargeter or native visibility implementation.

Validation pending: standalone identity tests; native Blender 4.5.17
registration, same-rig activation, equivalent reimport, different rest and
hierarchy rejection, FPS/NLA refusal, save/reopen and interactive modal
behavior. The working-container access failed during the attempt to
materialize the Blender binary. Do not release or merge on this evidence.
