# MMB-04: version 22 skeleton framing

Sample: chr_spikyhand_body_01_rig_realtime.mmb, 733469 bytes, SHA-256 70d3870a36f005770885907342fa8f033d22a0f173edcd8a422cf4efff970e24. Magic MMB 0x16. The 13 bone records retain u16-length names, 16 float matrices and signed 16-bit parent indices, but have no auxiliary index. At offset 0x437 is the mesh count (1), immediately after the last bone parent. No auxiliary table precedes it. Represent absent auxiliary records using the existing no-record sentinel 65535 and an empty byte string. No synthetic transform data.

Mesh msh_body uses flag 4, zero secondary descriptors, 10 palette entries (bones 3–12), primary word 1, 4 physical LODs, packed map 0x33333210. Same primary descriptors as weighted MMB24: position 11, weights 14, indices 15 in stream 0 (16 bytes), normal/tangent 61 and UV 19 in stream 1 (12 bytes). Existing LOD records and data range validation pass. Auxiliary header/tail data and MMBP/BNDS blocks remain in the existing unresolved MMB backlog.

| LOD | Vertices | Triangles |
|---:|---:|---:|
| 0 | 10594 | 18880 |
| 1 | 5618 | 9440 |
| 2 | 2119 | 2983 |
| 3 | 878 | 944 |

Total 19209 vertices, 32247 triangles across physical LODs. Maximum three nonzero influences per vertex, maximum normalized weight sum error 1.11e-16. All ten inverse bind matrices invert with max identity residual 7.41e-16. Decoded bounds lie within the header min/max across all four LODs. All four bind-frame constructions pass. No inline morphs in this body sample.

The 36-model corpus audit checks input SHA-256 against v0.23, compares all previously supported header fields and all 133 decoded model-LOD results field-for-field: unchanged. 35/36 models decode all physical LODs; 34/36 construct bind frames. MMB23 squirrel remains unsupported; Ride still fails shared bind construction (RIG-04).

56/56 local standalone tests pass. Four new regression tests cover old skeleton framing, equivalent geometry and bind frames, truncation, and explicit rejection of version 23 pending MMB-05. Only the observed version-22 layout is established; other MMB22 variants are not corpus-tested. No native Blender execution, CI or game binaries committed.
