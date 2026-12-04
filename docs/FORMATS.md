# Snowdrop observed-format reference

Scope: the supplied modern Rayman-era samples, not all Snowdrop titles. Little-endian unless stated. Unsupported layouts must be identified, not reinterpreted using a nearest matching schema.

## WEST archive and STF2 textures

The local extractor reads the observed WEST v43 TOC/chunks, raw and codec-19 zstd payloads. Resource names and chunks are explicit. Unavailable chunks are reported; partial resources are not emitted as complete. STF2 plans reconstruct the observed DDS payloads and mip chains; 12 Rayman textures and 138 mip levels were recovered. BC1 support is provisional for the four observed textures. Source compressed blocks are retained in DDS mode. See [STF2](../research/stf2.md), [full mips](../research/full_mips.md).

## MMB22–24 models

Header magic MMB plus version byte 22/23/24. Header extent matches the first decompressed archive chunk in the measured corpus. Bone names, 16-float column-major local matrices and signed parent indices are followed in v24 by per-bone auxiliary indices and a counted array of 48-byte records. Each auxiliary record is a column-major affine 3x4 inverse reference; the table is file-local, not an interchangeable global bind table. Mesh headers carry name, twelve bounds floats, vertex declarations, palette inverse binds and bone indices, logical LOD map and physical records. Bounds are AABB min/max, radius about origin, AABB center, radius about center and horizontal radius over the union of physical LODs.

- Eight low-to-high logical LOD nibbles; 15 is unmapped. Physical selection clamps shorter sections; logical selection omits unmapped sections explicitly.
- Primary per-LOD nine u32 words: vertex/index counts, aggregate index base in uint16 indices, aggregate stream0/stream1/index offsets, absolute file span offset and size, floating LOD metric (units unknown).
- Observed format IDs: 7 half4, 11 int16x4, 14/15 u8x4, 19 int16x2, 61 int8x4. Declaration stream/channel split in flags; schemas must match. Source position, normal, tangent, weights, indices, UVs, color and inline morph deltas decoded. Rigid index-only layouts imply unit weight. Preserve both influence sets, merge weights only by actual source bone. Normal W constant observed -1; tangent W is handedness. Blender Y-up to Z-up maps (x,y,z) to (x,-z,y); source UV becomes (u,1-v) and tangent sign reverses.
- GPU secondary stream: per vertex 16 bytes, short2 UV0 and six uint16 incident triangle references (FFFF unused), incidence across exact coincident positions. Separate deformation source record stream. Runtime primary output declarations are not stored arrays. Non-GPU secondary meshlet descriptors and clustered streams are decoded; auxiliary descriptor semantics unresolved.
- Pregeometry MMBP directory: total size and count, blocks with 4-byte MMBP, 4-byte tag, u32 version and block length, EoPD terminator. BNDS per-channel UV bounds, BNDV oriented box, RTLO and HRCC framed but unresolved. Raw unknown header/auxiliary/descriptor words are not interpreted as verified semantics.
- Inline morph semantic 9 half4: observed XYZ positional delta, W zero. Signed corrective weights are meaningful. Texture-backed morph format is blocked on missing data and shader evidence.

36 complete models, 186 headers and 722 physical mesh-LOD records formed the earlier audit. Structural accounting is not semantic completeness. See the MMB and rig documents in [evidence index](README.md).

## ANIM22/23 and ACL

ANIM header includes version, sample rate, duration, sample count, channel codecs, bone count; TYPE, PRNT, TRAI, ROTI, SCAI sections, length-prefixed ACL blob, NAME null-terminated strings and PART suffix. Track selectors have dense low-15-bit indices in two banks, FFFF unmapped. ACL uses its own track bitsets; do not index ACL tracks using the outer selectors. Observed legacy ACL version 5 (v1.3.5-compatible layout), FNV1a-32, per-bone R/T/S order, default/constant bitsets, little-endian constant float3, clip float3 min/extent, 16-byte segment descriptors, MSB-first packed varying values. Bit-rate codes 0 segment constant, 1–17 3–19 bits, 18 raw IEEE float32. Drop-W reconstructs sqrt(abs(1-dot(xyz,xyz))) and normalized rotation. Source local T*R(XYZW)*S. Root retained. Integer-frame decode and exact parent identity binding validated; subframe, additive/root policy, other codecs and state-machine consumers unresolved. See [ACL](../research/anim02_acl5.md), [Actions](../research/anim03_actions.md).

## BV2 documents

Magic FF 42 56 32 10. Five packed words: string count, object record count, flagged-tag count, body word count, tagged root. Word low two bits select 1/2/4 little-endian bytes shifted right 2, or marker 03 followed by literal u32. Dictionary length words (byte length <<1 | flag), NUL-terminated UTF-8 strings, body words, then record tags. Object indices 0–2 reserved; actual records start at 3. Table tag 0: array and pair counts, array words, keys, values. Atom tags 0 signed integer, 1 candidate float bits, 2 dictionary index >>3, 3 backward object reference >>2. Compact scalar/flag meanings remain incomplete. Record widths (decimal tags): 8/12/24/32 one; 16/72/80 two; 56/64 three; 40/48/88/92/96/104 four. Record 48 in connection arrays holds source node/pin, destination node/pin. Graph array IDs zero-based (corrects initial research assumption); shared states explicitly indexed. Never execute source graph code. Indexed snapshots preserve raw words; original packed byte representation and unsupported-file payload are not embedded.

## Rendering and facial graphs

Native graph mesh targets specify exact model/mesh and shader resource; shader pin labels resolve material inputs. Source connection and constants remain available independently of supported preview nodes. AG normal (A=X,G=Y, 128/255 neutral), B AO, Z reconstructed; hair direction AG encodes planar tangent with Z=0, not a normal. Body/clothes dry PBR R metalness/G roughness where traced, eye explicitly zero metalness. Hair RGBA root-to-tip/ID/depth/alpha; static UV transforms conjugated by V flip, AO second UV. Eye height red drives POM and height<1 mask; not a head cutout. Hair histogram compact scalar ambiguity remains unresolved; original hair BRDF and eye POM conversion not accepted. See [eye](../research/eye_surface.md) and [hair](../research/hair_surface.md).

Observed default Rayman visuals: 10 mesh targets, 312 input connections, 42 facial slots (37 driven, five zero); five root-child panels, signed mirror/gain/reference/clamp arithmetic. XYZ/radian convention is a candidate, not validated game semantics. Generic graph execution, dynamic material controls and other character drivers remain incomplete.

## Additional MMB primary encodings (mesh-loading follow-up)

No-palette, non-GPU headers use a u16 layout word with observed values 0/2, followed by the existing u8 physical count and u32 logical mapping. Static flag4/word2 carries seven-word meshlet descriptors; word0 does not. Non-GPU index mode1 uses u32 indices (all selected primary offsets and layout ledger use the corresponding width). Non-GPU UV format8 is two float32 values with stored scale0, format19 retains signed shorts divided by positive scale. Non-GPU sections may have zero UV layers. Static geometry has empty per-vertex weights and no armature modifier; bone attachment semantics remain unproven. The decoder still requires complete model payloads, and GPU 32-bit or unskinned layouts and unknown formats are rejected. Explicit `headers(...,declared_size=...)` is for first-chunk audits only, not conversion. See [research](../research/mesh_loading_gaps_v050.md) for measured evidence and validation limits.

Barbara MMB24 evidence: skinned GPU flags 1/2/6 are observed on CLOTH_SIM/CLOTH_RENDER sections with existing GPU record framing. Preserve flag in source and mesh metadata; no cloth simulation or automatic hiding inferred. Skinned non-GPU flag0 layout kind2 (word 0x20018) has the same seven-word meshlet descriptor as flag4. See research/barbara_mesh_v050.md.

### Additional v0.50.1 observations

The post-LOD u8 is a count (0–4 observed) of raw u32 color words, matching contiguous primary semantic8 format14 stream1 declarations. Preserve all words, meaning unresolved, and each vertex color layer separately. Static non-GPU format6 position/normal = float3, format5 tangent = float4, source values retained. Static flag0 layout2 carries meshlets too. MMB20 shares observed pre-auxiliary framing but lacks the final six section floats; all available samples partial. Float-primary secondary meshlet spans preserved opaque (no decoding claim). See research/mesh_color_float_v0501.md.
