# MMB-05: version 23 skeleton framing

Sample chr_squirrel_01_rig_realtime.mmb, 1926186 bytes, SHA-256 97c2bc60a22d44ce3f4a55a0bf21226d4666b7e591594c61484554f376e98ed1. Magic MMB 0x17. Its 51 skeleton records have the same name, matrix and signed parent framing as MMB22: no auxiliary indices or auxiliary table. Mesh count 3 at offset 0x1023. Reading MMB24-style auxiliary indices immediately desynchronizes the bone names. Enable this exact pre-24 framing for versions 22 and 23 only, retaining the explicit version whitelist.

Three non-GPU flag-4 sections with four physical LODs each, packed map 0x33333210. Body fur uses 24/12-byte primary strides, 28 palette entries; body 24/16, 41 entries including a vertex color descriptor; eyes 12/12, two palette entries, implicit rigid skin. Body and fur carry two four-byte weight sets and two four-byte index sets. Palette union 42 bones. Existing decoder handles these representations without alteration.

| LOD | Vertices | Triangles |
|---:|---:|---:|
| 0 | 10548 | 14307 |
| 1 | 6126 | 7152 |
| 2 | 2688 | 2260 |
| 3 | 976 | 715 |

20338 vertices and 24434 triangles total. 2398 vertices with more than four nonzero influences, maximum six. Maximum normalized weight sum error 1.11e-16. Inverse bind identity residual 2.22e-16. All four rest-frame constructions pass. No inline morphs. All twelve seven-word non-GPU secondary records have valid spans totaling 1006692 bytes; their payloads remain uninterpreted under MMB-09.

Full corpus audit verifies input SHA-256 against the previous audit, checks all previously supported headers and all 137 previously decoded model-LOD combinations field-for-field: unchanged. 36/36 complete models decode all physical LODs, 35/36 construct bind frames; Ride remains RIG-04. 186 mesh headers checked. 59/59 local standalone tests pass, including three new MMB23 fixtures (shared framing, six influences with reversed palette, truncation). Version 21 remains explicitly rejected. This is observed corpus coverage, not full format completeness or native Blender validation. No CI, game binaries or unrelated changes.
