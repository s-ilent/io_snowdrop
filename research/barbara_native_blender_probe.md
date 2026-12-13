# Barbara native Blender probe validation

User supplied portable Blender 4.5.17 Linux x64, build 2f5ec98689b8. Headless bpy and NumPy 1.26.4 execute. Initial shutdown segfault in injected libjemalloc / liboslcomp finalizer; removing inherited LD_PRELOAD, MALLOC_CONF and PYTHONMALLOC allows a normal exit (code 0). Network DNS prevents cloning GitHub into this execution sandbox; this is an independent native reproduction of the current rig equations, not a test of the full current addon checkout.

Original costume-shop MMB (297 controls) and original prize dance (359 samples) / intro (119 samples) recovered from supplied assets as in barbara_prize_dance_source_validation.md. Native test reconstructs rigid edit rest frames with the final stored head/tail zero-roll alignment, assigns FULL or NONE to source controls and FULL to all 297 deform helpers. Inverse reference matrices: 53 original auxiliary references and 244 inverses of full composed embedded rest globals; these are deliberately not asserted to be the original skin palette binds. Synthetic 594 weighted probe points, including single-bone and parent/child blends, evaluated via Blender armature modifier against analytical source skin matrices. All 478 samples in each of four configurations, with direct pose channels. Maximum errors in source coordinates:

| Inheritance | Axes | Edit rest matrix | Control matrix | Helper skin matrix | Probe vertex distance |
|---|---|---:|---:|---:|---:|
| FULL | converted | 1.858e-5 | 2.848e-5 | 1.438e-5 | 3.676e-6 |
| FULL | raw | 9.804e-6 | 1.909e-5 | 8.473e-6 | 2.332e-6 |
| NONE | converted | 1.798e-5 | 1.614e-5 | 1.674e-5 | 5.305e-6 |
| NONE | raw | 6.349e-6 | 5.530e-6 | 5.782e-6 | 1.781e-6 |

A second native test used a layered Action with quaternion hemisphere continuity, LINEAR channel keys, float32 key coordinates, scene 24 fps and sample times 1+i*24/60. Both clips evaluated at every original sample time, converted NONE configuration. Same maximum control and probe errors as direct channel test, and clean normal process exit. This supports the rig equations and roll fix, not original runtime inheritance semantics, actual MMB mesh/palette import, full ActionPlan implementation, or exporter parity. No importer code changes. The full checkout ZIP is the remaining environment dependency to execute the existing native addon gates on actual model geometry.
