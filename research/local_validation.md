# Local Rayman acceptance run

Use an installed Blender 4.5+ and ordinary Python. Do not use CI, upload models, or publish screenshots/derived .blend files. Keep fixtures and output outside the source tree. No need to obtain extra archives for the geometry gate.

The two complete MMB24 models were independently extracted again from parts 62 and 237. Compare SHA-256:

| File | Bytes | SHA-256 |
|---|---:|---|
| chr_rayman_01_rig_realtime.mmb | 5092388 | 46e45ebdbab0c95355d82b66ab816f3ec45086d504693063d11a5b5f3c4345d8 |
| chr_rayman_01_rig_realtime_hair.mmb | 2965637 | 5be66db277c3d90fe5244217b241b52c820f394961ff15307adb45eb93850cf1 |

If using the raw archive directory instead of the private fixture bundle, the README extraction command will recover these two resources. Run the standalone tests and local Blender smoke test first. Then:

```text
blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- /path/to/body.mmb /path/to/hair.mmb --report /path/to/character.json --save-blend /path/to/character.blend
```

Expected: 12 source sections, 10 assembled mesh objects, 35,949 vertices, 58,305 triangles, 250 bones, 42 morphs. The gate checks bone hierarchy and rest frames, triangle order, positions, all vertex weights, UV values, every individual morph and a weighted two-bone hierarchy rotation (def_spine_hips / def_spine_0). It compares evaluated Blender output against the decoded source arrays and rigid bind-space linear blend skinning, not the original game renderer. Position/matrix tolerance 1e-4 source units, UV tolerance 1e-5, weights 1e-6. JSON reports input hashes and per-mesh errors; errors produce a failing process exit via --python-exit-code. This enhanced gate is syntax-checked only; Blender is unavailable in the current development container.

Inspect the saved .blend locally: front/side/back at neutral pose; modest rotations of limbs, neck and spine; isolated ordinary eye/brow/mouth shape keys; preserve corrective outliers, do not clamp or reinterpret. Record screenshots privately and note visual issues separately from numerical gate results. Material slots should exist; actual image assignment is not a required pass while archive 370 is missing. Once textures arrive, supply a texture directory as the third positional argument and inspect UV orientation and channel usage. Report Blender version, exact commit, commands, logs, JSON and any minimal fixes. Do not weaken tolerances or change the format reader merely to pass the gate.
