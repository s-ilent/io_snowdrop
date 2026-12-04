# MMB-03: LOD header field widths

The first unsupported mesh in Teensie 03 was msh_weaponBall_03. Its flag is zero, no GPU source descriptors, word zero. Immediately after the word, five bytes at 0x7515 are 04 10 32 33 f3. The previous flag-0 branch misread these as u32 count 858918916 and u8 map 243. The correct interpretation is u8 count 4 followed by little-endian u32 map 0xf3333210, identical field widths to the other MMB24 layouts. Four valid 36-byte physical LOD records follow; all existing descriptor, aggregate total, index and span checks pass. No new geometry encoding or relaxed validation.

Teensie 03 now decodes all nine sections at all five model physical LODs, using existing physical-index clamping for four-record sections. All five rest frame constructions pass.

| Physical LOD | Vertices | Triangles | Morph channels |
|---:|---:|---:|---:|
| 0 | 56873 | 88976 | 22 |
| 1 | 30247 | 44701 | 22 |
| 2 | 11799 | 14213 | 22 |
| 3 | 4820 | 4517 | 22 |
| 4 | 1714 | 1508 | 22 |

Across all 182 mesh headers in 34 MMB24 files, map values break into eight low-to-high nibbles, each either a valid physical index or 15. Every physical index occurs. Observed patterns:

| Count | Map | Sections |
|---:|---|---:|
| 1 | f0000000 | 22 |
| 2 | 11111110 | 1 |
| 3 | 22222210 | 7 |
| 4 | 33333210 | 97 |
| 4 | f3333210 | 2 |
| 5 | 44443210 | 53 |

These support a logical-to-physical LOD mapping hypothesis, but 15's exact visibility/absence semantics and logical selection remain MMB-07; do not change physical selection yet. Three old flag-0 map values are corrected from f0 to f0000000. All other decoded header fields in previously supported models are unchanged.

Full 36-model corpus audit, with inputs hash-checked against previous audit: 34/36 decode all LODs, 33/36 construct bind frames, Ride remains RIG-04, only version 22 and 23 remain unsupported. All 128 previously decoded model-LOD combinations are field-for-field identical to v0.22. 52/52 standalone tests pass, three new fixtures covering a nonzero map, zero low map bytes and invalid counts. No native Blender execution or CI in this revision. No game binaries committed.
