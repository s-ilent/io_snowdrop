# Implementation backlog — Snowdrop Blender Tools

Baseline v0.20.0: 7c527a97da7ae52fce5eeed91364bde7b6f0d6d3. This is a completion checklist for the character importer, not a wishlist. No CI. No game binaries in the repository. Do not prioritize UI, posing conveniences or extraction wrappers over implementing missing data.

## Evidence

Six supplied archive parts: 15, 61, 62, 237, 318, 370. TOC: 980,002 paths, 172 extensions/categories including extensionless paths, 69,274 complete resources, 1,534 partial resources. Model corpus: 36 complete MMBs (34 v24, one v22, one v23), 533 partial. 22/36 pass every available physical LOD and bind-frame construction. First failures below are not exhaustive downstream failures.

Codex local acceptance (user-provided report): base 7fa696ff7a1826e051de9617c432650fbd99c0a5 plus two uncommitted fixes for file-local auxiliary indices and preservation of both auxiliary tables. Blender 4.5.0 Beta 531bc5ca6999. 22/22 standalone tests; native smoke and real character gate PASS. 10 objects, 35,949 vertices, 58,305 triangles, 250 bones, 42 morphs. Matrix error 2.7597e-05, rest 1.727e-07, UV 2.98e-08, morphs 1.208e-07–1.372e-07, hierarchical pose 6.12e-07. Reported coherent visual poses, ordinary morphs and normals; closed eyelids at bind pose. Corrective brow outlier confirmed in source. No actual textures in that run. Both fixes already covered in v0.19 (including shared auxiliary record validation). This is not native validation of v0.20. No need to repeat pose experiments unless a relevant implementation changes.

Status: DONE = implemented and evidenced within stated scope; OPEN = actionable; PARTIAL = implemented incompletely or provisionally; BLOCKED = required payload/evidence missing; DEFERRED = separate scope. Close only with implemented support and reproducible evidence; unknown bytes remain explicitly tracked.

## P0: Model completeness

| ID | Status | Gap | Completion criteria |
|---|---|---|---|
| MMB-01 | DONE | Non-GPU index-only rigid skin | All eight affected models decode all LODs; 33 sections and 135 mesh-LODs checked. Teensie Ride exposes RIG-04. See research/mmb01_rigid_skin.md. |
| MMB-02 | DONE | GPU index-only rigid skin | All three affected models decode all physical LODs and construct bind frames. Three sections, 12 mesh-LODs verified; see research/mmb02_gpu_rigid_skin.md. |
| MMB-03 | DONE | Correct non-GPU physical LOD count and packed map field widths | All nine Teensie 03 sections decode all physical LODs and construct bind frames. 182 MMB24 headers verified; see research/mmb03_lod_header.md. |
| MMB-04 | DONE | MMB22 skeleton framing | Spikyhand body decodes all four physical LODs and constructs bind frames; see research/mmb04_version22.md. |
| MMB-05 | DONE | MMB23 pre-auxiliary skeleton framing | Squirrel decodes all three mesh sections at all four physical LODs, including six-influence weights, rigid eyes, and bind frames; see research/mmb05_version23.md. |
| MMB-06 | DONE (observed corpus) | Inventory and enforce all 28 observed descriptor layouts across 186 meshes; previously unchecked GPU output declarations now validated. | All observed source attribute schemas accepted; detailed descriptor diagnostics. No actual unskinned, 32-bit-index, zero-UV or other vertex format samples. Further semantic interpretation remains MMB-10/12. See research/mmb06_vertex_schema.md. |
| MMB-07 | DONE (selection) | Eight-entry logical mapping implemented and validated across all 186 mesh headers and 288 model/logical-level combinations. Blender defaults to logical mode; physical mode preserved. Unmapped sections explicitly reported. | Runtime policy and distance thresholds remain MMB-07b; see research/mmb07_logical_lod.md. |
| MMB-07b | OPEN | Runtime LOD thresholds, exact engine behavior of nibble 15, and simultaneous all-LOD Blender import not implemented. | Identify threshold/visibility behavior from actual engine data; implement all-LOD import if required by release workflow. |
| MMB-08 | DONE (framing and bounds) | MMBP directory, BNDS UV rectangles and BNDV oriented boxes decoded. RTLO words and HRCC empty marker parsed. All observed payload bytes consumed. | Runtime meaning of RTLO/HRCC remains MMB-08b; see research/mmb08_property_blocks.md. |
| MMB-08b | OPEN | RTLO per-section zero words, HRCC empty marker: runtime semantics unresolved. | Find nonzero RTLO samples or relevant engine consumers; establish marker purpose. |
| MMB-09 | DONE (geometry) | Non-GPU secondary meshlet framing, positions, triangle indices and exact primary skin/shading correspondence decoded. 376 payloads, 14,327 meshlets verified. | Second descriptor semantics remain MMB-09b; see research/mmb09_meshlets.md. |
| MMB-09b | OPEN | Second meshlet descriptor array (16 bytes per meshlet), four raw words; runtime meaning unresolved. | Identify fields using independent evidence; investigate exact secondary position rounding. |
| MMB-10 | DONE (stored records) | All 378,068 GPU UV/adjacency records decoded; 2,069,540 triangle references verified against position-based incidence. | See research/mmb10_12_gpu_layout_tangents.md; runtime semantic 1 and adjacency selection/consumer remain MMB-10b. |
| MMB-10b | OPEN | GPU runtime output semantic 1, adjacency face ordering/selection and shader consumer. | Establish with engine evidence. |
| MMB-11 | DONE (structural ledger) | Header extent, primary index base, aggregate offsets, LOD float metric representation and twelve bounds floats identified. All 36 files accounted for with no unclassified gaps/trailing data. | See research/mmb10_12_gpu_layout_tangents.md; semantic unknowns remain MMB-11b. |
| MMB-11b | OPEN | Opaque header word, remaining flags/layout/GPU extra bits, post-LOD floats, optional/post words, final six floats, exact LOD metric units. | Determine field meanings from actual engine/resource evidence; byte ranges now known. |
| MMB-12 | DONE (observed vertex conversion) | Normal W constant raw -1 throughout corpus; tangent W supported as handedness by 99.55% of comparable corners; Blender tangent direction and V-flipped sign converted. | See research/mmb10_12_gpu_layout_tangents.md; exact normal-W meaning and tangent generation remain MMB-12b. |
| MMB-12b | OPEN | Normal W constant purpose, original tangent-generation algorithm, native Blender attribute validation. | Trace actual shader consumer; validate custom attributes in Blender. |
| MMB-13 | DONE (observed corpus) | All 36 complete models decode every physical LOD, 186 headers and 722 distinct mesh-LOD records. No skipped mesh sections. | Ride bind conflict remains RIG-04; uninterpreted blocks and attributes remain independently tracked. |

Post-MMB-01 corpus: 30/36 decode all LODs; 29/36 also construct bind frames. The previously working 22 models/80 model-LOD combinations are field-for-field unchanged. Six parser failures remain (MMB-02/03/04/05); one independent bind conflict (RIG-04).

Post-MMB-02 corpus: 33/36 decode all LODs; 32/36 also construct bind frames. All 116 previously decoded model-LOD combinations are field-for-field unchanged, including Teensie Ride geometry. Three parser failures (MMB-03/04/05) and one independent bind conflict (RIG-04) remain.

Post-MMB-03 corpus: 34/36 decode all LODs; 33/36 construct bind frames. All 128 previously decoded model-LOD combinations are field-for-field unchanged. Three old truncated map values corrected. All 34 complete MMB24 models decode; MMB22/23 and RIG-04 remain.

Post-MMB-04 corpus: 35/36 decode all LODs; 34/36 construct bind frames. All 133 previously decoded model-LOD combinations are field-for-field unchanged. MMB23 and RIG-04 remain.

Post-MMB-05 corpus: 36/36 decode all physical LODs; 35/36 construct bind frames (Ride remains RIG-04). All 137 previously decoded model-LOD combinations are field-for-field unchanged. 186 mesh headers verified. This closes observed outright parser failures, not the remaining uninterpreted data or native Blender acceptance.

Post-MMB-06 corpus: 36/36 decode all physical LODs; 35/36 construct bind frames; all 141 model-LOD outputs and previously decoded header fields identical to v0.25. 28 layouts (10 non-GPU, 18 GPU), 722 distinct physical mesh-LODs, 1,259,983 vertices, 1,836,960 triangles. 65 standalone tests. No new format IDs found. MMB-10/12 retain the unresolved data meanings.

Post-MMB-07 corpus: 288/288 model/logical-level selections match their mapped physical records, including 24 unmapped section selections in seven models at logical level 7 (five entire models unmapped). All 141 physical model-LOD outputs unchanged. 71 standalone tests pass. 36/36 physical model decoding remains intact; RIG-04 unchanged. Logical selection complete; runtime semantics tracked separately as MMB-07b.

Original first-failure inventory:
- MMB-01: Rabbit 01 msh_eyes_lowPoly; Rat 01 msh_eyes_lowPoly; Skeleton 01 msh_guitare; Skeleton 02 msh_armRight_lowpoly; Teensie King msh_kingDiamond; Princess msh_princessDiamond; Queen msh_queenDiamond1; Ride msh_prisonerClothes.
- MMB-02: Rabbid 01 msh_teeth (includes bs_teeth_bwah morph); Teensie 02 msh_wateringCan_02; Teensie 04 msh_scalp_04.
- MMB-03: Teensie 03 msh_weaponBall_03.
- MMB-04: chr_spikyhand_body_01_rig_realtime.mmb, version 22.
- MMB-05: chr_squirrel_01_rig_realtime.mmb, version 23.

## P0: Rig and morph data

| ID | Status | Gap | Completion criteria |
|---|---|---|---|
| RIG-01 | DONE (record decoding) | 3364 auxiliary affine inverse reference matrices decoded; exact complement of palette union in all 34 MMB24 files. | Typed file-local transforms exposed. Residual runtime reference semantics remain RIG-01b. See research/rig01_02_reference_transforms.md. |
| RIG-01b | OPEN | 60 auxiliary transforms differ from inverse embedded pose; four Teensie prop entries have tiny scales and extreme inverse pivots. Cross-file inverse binds can differ. | Establish reference/hidden-prop behavior, avoid blindly replacing bind transforms. |
| RIG-02 | DONE (native v0.35 sampled gate) | Codex reports Rayman affine pass with 450 bones and 7.16e-7 vertex error, including morph and hierarchical pose checks. | Runtime default-pose semantics remain open; carry-forward rest fix and newer adapters require rerun. See research/local_validation_v035.md. |
| RIG-03 | PARTIAL | Native attachments, mixed skeleton assembly, bone remapping, visibility/costume controllers absent | Resolve source resource links and correct attachment transforms, not guessed filename relationships. |
| RIG-04 | DONE (observed per-mesh conflict) | Codex reports Teensie Ride native pass: 214 bones, distinct per-bind helpers, vertex 3.97e-7. | Conflicts within one mesh remain unsupported; rerun latest revision. |
| MORPH-01 | PARTIAL | Inline semantic 9 half4 xyz; 42 names recovered; corrective brow outlier 0.91857 confirmed source value. No corrective drivers or alternate encoding. | Resolve scaling/space/channel meanings and corrective association, no clamping; decode observed variants. |
| MORPH-02 | BLOCKED | Texture-backed blendshape DDS (parts 324/450); character GPU shader implementation still unidentified. vertex_morph.h is terrain/water LOD stitching. | Decode vertex indexing, deltas, packing and relationship to inline data; import appropriate keys. |
| MORPH-03 | PARTIAL | Opt-in native facial driver adapter implemented: 42 source bindings, signed weights, both axes, 127176 reference weight checks across 509 clips. | Native Blender evaluation, actual Snowdrop Euler/selector convention and further graph variants remain; see research/morph03_facial_drivers.md. |

## P0: Native materials and relationships

| ID | Status | Gap | Completion criteria |
|---|---|---|---|
| DOC-01 | PARTIAL (structural reader implemented) | BV2 marker 0x10, string dictionary, packed word stream, 16 record tags, tables and object references decoded. 546/546 sampled documents fully consumed. | Confirm all scalar/compound semantics, broaden graph/layer corpus, implement native consumers; see research/doc01_morph03_bv2.md. |
| DOC-02 | OPEN | Juice documents (27,704 complete); include/reference structure unimplemented | Parse syntax and resource references without executing scripts. |
| MAT-01 | PARTIAL | Opt-in graph-driven Blender material import implemented, all 10 explicit targets and 312 input connections preserved; 12 source sections matched using exact duplicate checks. | Validate Blender runtime, expand graph variants; see research/mat01_03_facial_stage.md. |
| MAT-02 | PARTIAL | Five editable shadergraphs decoded; native pin labels and selected body, eye and hair routes traced. | Resolve remaining BV2 scalar semantics, local compounds and compiled shaders; do not guess packed channels. |
| MAT-03 | PARTIAL | Body/clothing normal packed channels; tangents and sign; roughness/metallic/AO/subsurface/emission/opacity masks; color spaces | Reconstruct supported surface parameters and link appropriate Blender nodes; preserve unknown inputs. |
| MAT-04 | PARTIAL | Eye POM reference; both hair shader families trace exact AG planar strand direction, UV transforms, root-tip histogram compounds and separate AO UV. Four hair targets and original direction maps measured. | Native POM/clearcoat, histogram scalar encoding, Marschner lighting, dynamic offsets and native validation remain; see research/eye_surface.md and research/hair_surface.md. |
| MAT-05 | PARTIAL | UV atlas and V conversion implemented; textured v0.20 native validation absent | Actual images assigned for expected meshes, verify rendered atlas orientation, hair opacity and channel usage. |

## P1: Animation and additional character data

| ID | Status | Gap | Completion criteria |
|---|---|---|---|
| ANIM-01 | PARTIAL | ANIM22/23 ACL envelope parser integrated; all 552 Rayman-named ACL payloads decode integer samples. | Other codecs and suffix records remain open; see research/anim01_binding.md and research/anim02_acl5.md. |
| ANIM-02 | PARTIAL | Observed ACL version-5 variable formats decoded, with integer-frame sampling, checksum, default/constant tracks and source local TRS conversion. Rayman reference pose matches MMB local matrices within compression error. | Native ACL cross-check of animated tracks, subframe playback, root-motion policy and other codecs remain; see research/anim02_acl5.md. |
| ANIM-03 | DONE (native sampled skeletal playback) | Codex v0.35 + fixes: 8 clips, 503 samples, vertex 3.42e-5, raw axes and Action persistence pass. | ACL subframe parity, game runtime semantics, facial drivers, retargeting and root-motion extraction separate; deep face bone precision exception recorded. See research/local_validation_v035.md. |
| ANIM-04 | OPEN | .serveranim (1775 complete), .manimsys (276), .manimsubsys (54) | Identify data relationships and character-relevant animation control data. |
| ANIM-05 | BLOCKED | animationmapping/list, animconstantmapping/list, manimevent/track, manimsync, manimsysbin, mbakedaniminfo, biksolver_graph | Inspect sample payloads when available; implement character-relevant links, mapping and events. |
| PHY-01 | OPEN | .mphys (642 complete) collision/physics resources unparsed | Determine shape, bind/attachment and collision geometry for optional character import; simulation not necessary for static character release. |
| LEG-01 | DEFERRED | Kingdom Battle/SoH MMB9–12 and older BVM/animation readers exist in separate research bundles, absent from current add-on | Reintegrate if supporting Rabbids games is a release requirement; do not advertise support now. |

## Extraction maintenance (not current development priority)

| ID | Status | Gap |
|---|---|---|
| ARC-01 | PARTIAL | WEST v43 observed variant only, raw and codec 19; other archive versions, codecs, metadata/checksum candidates, install-part tables and suffix variants unsupported. |
| TEX-01 | PARTIAL | STF2 specific 2D BC1/4/7 layout; 12 actual full chains verified. Native DDS header records (55), other STF2 layouts, formats, arrays/cubes/volumes, packed tail metadata, other texture containers (.tif etc.) unsupported. |
| TEX-02 | PARTIAL | Legacy BC1 DDS loses sRGB flag; actual texture interpretation determined by usage. |
| ARC-02 | PARTIAL | 533 partial MMBs and 1001 partial DDSs cannot be fully decoded without corresponding archives; broader corpus needed after current 36. |
| TOOL-01 | PARTIAL | Extractors are external scripts; Windows libzstd/Pillow setup and direct archive import not yet tested as complete user workflow. |

## Complete available resource inventory (by extension)

| Extension | Indexed | Complete | Partial | Support in current repository |
|---|---:|---:|---:|---|
| .mmb | 103475 | 36 | 533 | partial model decoder |
| .dds | 13903 | 31 | 1001 | subset; 12 actual tested |
| .anim | 5486 | 2748 | 0 | none |
| .serveranim | 2541 | 1775 | 0 | none |
| .juice | 52835 | 27704 | 0 | none |
| .mgraphobject | 52310 | 31855 | 0 | none |
| .mlayer | 14586 | 4153 | 0 | none |
| .manimsys | 320 | 276 | 0 | none |
| .manimsubsys | 68 | 54 | 0 | none |
| .mphys | 656 | 642 | 0 | none |

Other indexed resource categories have no complete supplied sample and are not supported. General scene/terrain/scatter/lighting/camera/UI/audio/gameplay/localization and scripting are outside immediate character release; .mlayer scene assembly is separate from decoding its BV2 document. Do not confuse archive listing with semantic format support.

## Release gates and execution order

1. MMB-01/02/03/04/05/06/13 completed for observed corpus; MMB-07 selection completed; MMB-08 framing and bounds completed; MMB-09 geometry completed; MMB-10 stored adjacency, MMB-11 structural ledger, MMB-12 vertex conversion completed; next RIG-01/02 and RIG-04, then native materials and morphs. Record actual attributes and downstream failures.
2. Account for ignored MMB fields (07–12), auxiliary transforms (RIG-01/02) and inline morph interpretation (MORPH-01). In parallel decode available BV2/Juice, then native associations.
3. Material shader resources and texture-backed morphs as available. Validate actual textured import. Do not invent source data.
4. Animation reader and Actions; other character resource links.
5. Release documentation and cleanup, only after implementation. Current standalone 40 tests are a baseline, not completeness. Local Blender acceptance on actual assets at release revision; no CI. No repeated pose work unless new code requires regression testing.

First usable character release requires all observed character mesh variants in the complete corpus, meaningful skeletal data and morph support, source-driven basic materials, explicit remaining unsupported data, and actual Blender validation. Full character support also includes animation. No full-game or all-Snowdrop coverage claim.

## Source-first architecture follow-up (v0.42)

- Implemented indexed BV2 snapshots and data-driven preview profile; facial association independent of shader conversion. Actual default visuals preserve all 312 inputs and 42 shape bindings even when five shadergraphs are absent. Native Blender save/reopen acceptance pending.
- Next: extend persistent source records to all MMB LODs and ANIM payloads, resolve recursive external graph dependencies and compact BV2 scalar semantics, then consume verified source data in material/driver adapters. Do not mistake source coverage for runtime conversion support.
- Current contracts: [architecture](docs/ARCHITECTURE.md), [formats](docs/FORMATS.md), [workflow](docs/WORKFLOW.md), [evidence](research/source_first_v042.md).

## v0.43 candidate: selected source records, LOD deferral

- Selected model source snapshot and Blender adapter implemented; no all-LOD geometry ingestion, no new LOD selector or runtime policy. Preserve original header references without copying unselected geometry. Next source archive target: ANIM, then recursive graph dependencies. Full current parser and native regression pending.
- MORPH-02: parts 71 and 318 recovered. All 4 specialized Rayman morph shaders extracted as readable source. UV1 indexes a texel column, morph ordinal is row, alpha gates signed RGB displacement with X reflection. Parts 324/450 still required for actual texture data. See research/texture_morph_shader_evidence.md.

## v0.44 candidate: animation source persistence

- Exact ANIM bytes, typed envelope and supported ACL track/segment records archived independently of rig binding. Unsupported codecs retained raw with explicit diagnostic. Added source-only Blender import and Action source link; no changes to Action sampling or LOD policy. Next: recursive native graph dependency resolution. Native gate and full current regression pending.

## v0.45 candidate: recursive graph dependency discovery

- New bounded path-candidate traversal with raw and indexed graph records, no execution. Optional exact-root character shadergraph resolution and source-only graph import. Non-graph references are inventory-only; candidate edges do not assert runtime semantics. Real Rayman graph walk: 12 decoded documents, 4,586 records, 38 identities and 74 candidate edges (69 literal, five sidecar). Missing external normal-transform compound is in part 10. Next Juice source decoding; native Blender and full repository gates pending. All-LOD ingestion remains deferred.

## v0.46 candidate: Juice source ingestion

- DOC-02: observed Juice metadata dialect implemented, 29,714 extracted entries / 159 distinct payloads all structurally decoded and exact bytes retained. Source-only Blender importer and corpus audit tool. Fruit schema loading and other Juice dialects are open. 161 PhysFileDescription records refer to 141 distinct .mphys paths; 134 paths differ from indexed case only. Preserve spelling; explicit collision-checked casefold resolution is future work. Two referenced Fruit schemas indexed in parts 22 and 40. Next ANIM-04, then PHY-01. Candidate native gate pending; no LOD changes.
- User-provided Codex native v0.42 acceptance at e93cd76: 143/143 standalone, smoke, neutral, affine Rayman/Teensie, acting_angry Action and facial gate passed (42 slots, driver 1.1e-7, vertex 8.1e-7). This is a new accepted baseline, not a gate for v0.43–0.46. See research/local_validation_v042.md.

## v0.47 candidate: animation-system source ingestion

- ANIM-04: structural decoding and source indexing complete for available 307 .manimsys, 68 .manimsubsys and 1,775 .serveranim resources. Source import and graph traversal index implemented; all bytes preserved. MotionDB, state/transition semantics, channel events, clip association and runtime behavior remain open. Four isolated regression tests and real corpus pass; native gate and full repository regression pending. Next PHY-01. LODs remain deferred.

## v0.48 candidate: physics envelope source ingestion

- PHY-01: 652/656 indexed resources extracted (529 unique), all PHYS envelopes decoded, 709 primary records, 530 tag-4 plane sets, 8,247 plane equations, 681 secondary groups, 1,211 Havok TAG0 blocks. All SDKV 20230200. DATA internals remain opaque; 179 primary records lack explicit planes. Need plane intersection validation, then Havok object layout investigation and collision conversion only after source semantics. 4 missing resources in archive parts 1000/1001. All 141 distinct Juice physics references resolve with explicit inventory casefold option (7 exact/134 unique); no automatic filesystem fallback. Three isolated tests pass, native gate pending. LODs deferred.
- Original v0.43–0.48 source-ingestion sequence implemented as stacked candidates, not release acceptance. Next prioritize cumulative local validation, then source archive consolidation and remaining resource semantics. Keep main at accepted v0.42 until gates pass.

## v0.49: unified selected-resource database

Persistent shared SQLite store, decoder dispatch, content deduplication, resource identities and candidate edges, optional default-on Qt extraction integration and read-only Blender source record import. Four isolated tests and mixed-format corpus checks pass. Full regression, current MMB integration and native Qt/Blender gate pending. Next: persistent/full TOC-backed catalogue, database resource browser and direct native model/material conversion consumers. LODs deferred.

## Mesh-loading gap follow-up

Header census expanded to 569 available first chunks (533 incomplete). Implemented observed unskinned layout word and meshlet flag framing, static empty weights, non-GPU 32-bit indices, float2 UV format8/zero scale and UV-less non-GPU sections; Blender skips armature modifier for static and UV0 activation when absent. Existing all-LOD import remains deferred. Three new helper tests pass, independent primary audit 3431/3436 (five format6 unsupported). Exact current parser/Blender regression and full new-variant samples still pending. Next: inspect static multi-color layout and format5/6; MMB20; remaining flag/header variants; static placement via graph data; broaden full corpus via parts 233 and 239–244. See research/mesh_loading_gaps_v050.md.

## Barbara sample follow-up (v0.50)

Five complete MMB24 files supplied. Fixed observed GPU cloth flags1/2/6 and flag0 skinned meshlet layout; 82 physical records verified in isolated geometry reader. Conservative compatible subset/superset skeleton remapping and automatic affine fallback for cross-section bind conflicts implemented; 103683 combined realtime vertices reference-parity checked, native gate pending. Costume-shop hair materially incompatible with realtime controls, not merged. See research/barbara_mesh_v050.md. Next multi-color, formats 5/6, MMB20 and broader full-corpus validation. All-LOD import deferred.

## v0.50.1: multicolor, float geometry and MMB20 framing

Counted color words and semantic8 channels 0–3, static float3 position/normal and float4 tangent, static flag0 meshlet headers, observed MMB20 tail omission implemented. Exploratory framing 569/569 first chunks; 3925/3925 available non-GPU primary records verified. Float-primary secondary meshlets intentionally opaque, all ten MMB20s incomplete. Three isolated helper tests pass; exact parser and Blender native gates pending. Next: complete resource corpus and remaining legacy MMB9–12 reintegration; resolve secondary meshlet/placement gaps without claiming unavailable payloads. See research/mesh_color_float_v0501.md. LODs deferred.
