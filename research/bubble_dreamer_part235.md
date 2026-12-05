# Bubble Dreamer: wide GPU adjacency (part 235)

New user-supplied sdf-A-0235.sdfdata completes 39 MMB24 models when combined with existing part 62. All 39 complete payloads extracted. Baseline production parser blob a8d500d090d335fad4673219a6f14f760e39bfc7 decoded logical LOD 0 of 38/39; Bubble Dreamer failed at its msh_hair GPU header.

Asset: steambot/baked/art/characters/chr_bubbledreamer_01/rig/chr_bubbledreamer_01_rig_realtime.mmb (12,989,758 bytes, 338 bones, eight sections). Hair header flag 4, layout word 0x01000008, extra u32 0x07000000 and u8 1. Existing observed GPU header accepted high byte 6 and u8 0. Hair's secondary adjacency stream is exactly 32 bytes per vertex for each of five physical records: UV0 two i16 followed by seven u32 triangle ordinals, 0xffffffff trailing sentinel. Primary index stream is still u16 vertex indices. The highest-detail hair contains 42,690 vertices and 73,498 triangles, so triangle ordinals need more than 16 bits. Preserve the original header fields; no inference of unrelated opaque bits.

Narrowly accept the observed header tuple only, validate exact secondary size, UV0 correspondence and all adjacency sentinels, uniqueness, bounds and position incidence with the widened record. Existing six-u16 layout unchanged. Selected source snapshots retain adjacency stride and raw spans. No changes to selected-LOD import policy.

Real asset results with modified parser:
| Physical level | Hair vertices | Hair triangles | Valid adjacency references |
|---|---:|---:|---:|
| 0 | 42690 | 73498 | 238319 |
| 1 | 18589 | 28947 | 97797 |
| 2 | 8870 | 11615 | 42958 |
| 3 | 4672 | 4580 | 18101 |
| 4 | 1712 | 1426 | 5849 |

Total 76,533 hair vertex records, 403,024 triangle references, 25,672 values >=65535, max 73497. Full physical decode passes levels 0–4 (shorter sections clamp under existing physical mode). Logical LOD0 selects all eight sections, 101,491 vertices, 171,506 triangles. Neutral rest-frame planner passes; affine planner 634 nodes. Layout ledger accounts for every byte (12,986,140 decoded, 2,316 unresolved, 880 framed, 422 padding). Selected source spans byte-exact and bounded JSON round-trips.

Tested against local earlier checkout with the exact unchanged baseline parser and GPU adjacency module, then patched blobs ac252670e5451e603777837931fe3d89a5df9925 and 9424235fc34da4f587aedbf2f4b2bb560f689a74. Native Blender execution, texture association and current full repository suite not run. No game files or synthetic fixture suite committed.
