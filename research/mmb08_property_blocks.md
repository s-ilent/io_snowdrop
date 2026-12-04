# MMB-08: pre-geometry property directory

All 36 complete MMB22–24 samples have a property directory between the last mesh header and the first geometry span. At the exact header end, u32 total directory length (including this prefix and terminator), u32 block count, then blocks: 4-byte MMBP magic, 4-byte type tag, u32 property version (observed 0 or 1), u32 total block length (including 16-byte block header), payload. The final four bytes are EoPD. No magic-string searching needed. Empty gap accepted for synthetic fixtures/absent directory. Enforce lengths, counts, supported versions, unique tags, complete payload consumption, and terminator. Unknown tags explicitly rejected.

| Tag | Files | Record |
|---|---:|---|
| BNDS | 36 | Each mesh: u8 UV count, then float4 (minU,minV,maxU,maxV) per channel |
| BNDV | 33 | Each mesh: float3 center and three float3 scaled half-axis vectors |
| RTLO | 35 | Each mesh: u32 word, all observed words zero |
| HRCC | 10 | Empty block |

BNDS counts match the actual vertex UV declarations. Across 225 UV rectangles, the highest-detail decoded extrema agree within half a quantization step (plus float rounding). Worst absolute difference 0.000121654. These are source-space UV rectangles, not geometric spheres.

BNDV: 179 boxes, all three half-axis lengths positive. Maximum deviation of the normalized-axis Gram matrix from identity 1.38e-6; maximum highest-detail vertex excess beyond the projected half-extent 7.64e-6 source model units. This establishes the oriented box interpretation. No invented Blender geometry or duplicate UV layers. Preserve source-space metadata for research and future consumers.

RTLO and HRCC have established framing but unknown runtime semantics. No inferred raytracing or visibility behavior. Tracked as MMB-08b. Other header and secondary payload gaps remain separately tracked.

78/78 standalone regression tests pass, including seven new property block tests. The corpus comparison excludes only the newly added properties metadata; existing geometry fields are unchanged on successful comparisons. No native Blender execution or CI. No game binaries committed.
