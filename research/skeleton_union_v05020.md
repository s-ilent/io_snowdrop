# Conservative skeleton union (v0.50.20)

Integrates the tested v0.50.18 candidate with the v0.50.19 main-line hotfix. The
existing explicitly selected compatible-skeleton merge now appends missing
branches in deterministic parent-before-child order. Pure API allow_union
remains opt-in. Blender Merge compatible skeletons enables union for manually
selected components. Requires a connected non-root overlap graph, no new
independent root, matching shared parents, auxiliary matrices and active
reference locals. Existing geometry-owner policy for unused differences
remains. Source mesh palettes retain exact inverse matrices; conversion
indices are remapped. Source metadata, file-local bones and auxiliary data
are retained. Auto uses affine source pose, explicit neutral bind rejected.

## Original-asset native acceptance

Blender 4.5.17. Extracted original model resources from available parts
40, 62, 237; animation resources from available original archives. Tested
standard axes/FULL and reversed selection/raw axes/compensated scale.
Both cases build exactly one armature; rest and animation oracle evaluates
each file independently, preserving original inverse binds and default
locals for controls absent from a subset clip. No game assets distributed.

| Case | Controls | Added | Meshes | Evaluated vertices | FULL rest max error | Compensated rest max error |
|---|---:|---:|---:|---:|---:|---:|
| Skeleton body/moustache/hat B | 94 | 1 | 9 | 50164 | 1.34063e-6 | 2.24496e-7 |
| Seabreather body/head/tail | 68 | 24 | 5 | 20637 | 5.69592e-7 | 3.84353e-5 |

Skeleton original 2-sample reference ANIM passes in both modes (worst
1.35267e-6). Seabreather five original gameplay clips (head attack,
fastattack, fly, suffer intro/loop) pass in both modes, first/middle/last
samples. Worst FULL 1.84780e-6, compensated 4.02320e-5. Across all four
configurations 921094 vertex comparisons including rest. Errors are
in source coordinate units. Two high-poly clips rejected on hierarchy.
Eight other structurally compatible Seabreather clips fail the existing
ACL sample-codec gate (has-scale/segment-range variants), not the union.
Do not interpret a structural binding pass as playback support. No full
original-engine parity asserted. Regression script records codec skips.

## Automatic assembly evidence

Original part-14 Skeleton visuals compound directly targets body, moustache
and hat B. This supports a source-defined assembly candidate, subject to
visibility/variant semantics. The Seabreather generic visuals compound
targets the high-poly model only. Separate realtime body, head and tail
visuals and UAF graph objects exist. Their compatible union is a useful
explicit editing option, not proof the original runtime creates them as
one character. Do not automatically combine all models in a folder.
The next milestone should identify explicit source composition and variant
relationships and retain independent assemblies when the source does.
