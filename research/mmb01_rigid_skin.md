# MMB-01: non-GPU rigid skinning

The non-GPU descriptor layout uses position (11,0,0), indices (15,3,0), normal (61,4,128), tangent (61,5,128), UV (19,7,128); no semantic 2. Primary strides 12/12 for this layout. Inspect all physical LOD payloads, not only the first failing mesh.

33 affected mesh sections, 135 physical mesh-LOD records, 102,216 vertices, 132,477 triangles. Six mesh sections have more than one palette bone; skeleton segmented forearms use 13, segmented feet eight, rabbit/rat eyes two. Every index tuple was (k,0,0,0), k within the mesh-local palette. Every triangle had all three vertices bound to the same palette index. This supports one implicit unit influence, not equal weighting or binding everything to palette zero. Decoder only extends non-GPU path; rejects secondary index descriptors or nonzero unused index bytes. Existing sum/range checks and palette remapping reused.

| Model | Physical LOD count | LOD0 sections | LOD0 vertices | LOD0 triangles | Bind construction |
|---|---:|---:|---:|---:|---|
| Rabbit 01 | 5 | 3 | 12830 | 14542 | PASS |
| Rat 01 | 5 | 3 | 6502 | 9384 | PASS |
| Skeleton 01 | 5 | 6 | 50203 | 83408 | PASS |
| Skeleton 02 | 4 | 15 | 19135 | 22488 | PASS |
| Teensie King | 4 | 4 | 7987 | 9744 | PASS |
| Teensie Princess | 4 | 4 | 6918 | 7868 | PASS |
| Teensie Queen | 4 | 4 | 13270 | 15688 | PASS |
| Teensie Ride | 5 | 12 | 34869 | 53292 | RIG-04 |

All eight parse all LODs. Ride inverse bind matrices differ between costume sections at every LOD: def_hat_0 (prisoner clothes vs queen clothes, max component difference 0.48996323); def_headSquash_up, def_headBack_0, def_headBack_1 (body vs queen hair, max ~0.601815). Do not weaken shared bind check. This is not a parser failure and needs separate per-mesh bind support.

Full 36-model corpus rerun with SHA-256 matched inputs; 30 decode, 29 decode and produce rest frames. Original 22 models across 80 model-LOD combinations compared field-for-field (bones, auxiliary bytes, every decoded Mesh field) to v0.20: identical. Six still fail: three GPU layouts, one LOD header, versions 22/23. 44/44 local standalone tests pass, including four new rigid fixtures. No native Blender execution in this revision, no CI, no game binaries committed. Existing Blender vertex group creation consumes unit weights without adapter changes.

