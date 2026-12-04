# MMB-06: vertex representation inventory and strict schema

Observed complete corpus: 36 files (34 MMB24, one MMB22, one MMB23). 186 mesh headers (122 non-GPU, 64 GPU), 28 descriptor combinations (10 non-GPU, 18 GPU). 722 distinct physical mesh-LOD records, 1,259,983 vertices, 1,836,960 triangles; 223 GPU mesh-LOD records / 378,068 GPU vertices. Counts here are distinct physical records, not repeated clamped model-LOD selections.

| Semantic | Format | Record | Role |
|---|---:|---|---|
| 0 | 11 | 4 signed 16-bit | Position with W scale |
| 1 | 11 | 4 signed 16-bit | GPU primary output declaration; precise meaning unresolved |
| 2 | 14 | 4 unsigned bytes | Weight set 0 or 1 |
| 3 | 15 | 4 unsigned bytes | Palette-local indices, rigid or weighted |
| 4 | 61 | 4 signed bytes | Normal XYZ; W interpretation MMB-12 |
| 5 | 61 | 4 signed bytes | Tangent; handedness/convention MMB-12 |
| 7 | 19 | 2 signed 16-bit | UV channel 0, 1, 2 divided by recorded scale |
| 8 | 14 | 4 unsigned bytes | Vertex color channel 0 |
| 9 | 7 | 4 half floats | Inline morph displacement, experimental interpretation |

UV channels: 159 sections have one, 15 have two, 12 have three. Weight sets: 39 rigid index-only, 81 one weight set, 66 two weight sets. Vertex colors in 35 sections. 17 sections with inline morphs, 267 named channels summed across sections. All observed index buffers use 16-bit triangle indices. No actual sample uses unskinned geometry, zero UV channels, 32-bit indices or additional format IDs. Do not invent layouts for hypothetical variants.

Non-GPU stream 0 declares position/skin; stream 1 declares normal, tangent, UV and optional color. GPU secondary source stream 0 contains position, skin, normal, tangent and optional named morphs. GPU primary stream 0 always declares semantic 0 and 1 format 11 and semantic 4 and 5 format 61 (24-byte output stride). However, 219/223 actual GPU primary records have zero stored bytes in this stream and four have eight bytes fa7ffa7ffa7ffa7f. This is evidence that the declaration describes a runtime-generated output stream rather than a second stored vertex array. Do not invent a semantic-1 vertex field or read beyond the stored span. The separate 16-byte per-vertex secondary span remains MMB-10; non-GPU secondary payloads remain MMB-09.

The old parser validated source attributes but accepted arbitrary known-width GPU primary declarations as long as UV/color existed. New schema checks enforce exact observed semantics, format, stream, and channel; missing, duplicate, extra, or incompatible declarations fail explicitly. Descriptor errors include mesh, table, byte offset, format, semantic, channel and stream. Blender and preparation entry points supply source name and requested physical LOD. Selected UV and weight errors include actual section LOD and vertex index. Six malformed-descriptor tests added; 65/65 standalone tests pass. Full corpus re-run with input hashes verified against v0.25: all 36 models decode, 35 construct shared bind frames, Ride remains RIG-04. All 141 model-LOD outputs and previously parsed header fields are identical to baseline. No CI, Blender runtime execution, or game binaries committed. Observed-schema coverage is complete; semantic meaning and unknown payload work remain tracked independently.
