# Snowdrop Blender Tools — v0.41.0 (experimental)

Modern MMB22–24 character importer, targeting Rayman Legend Untold. No game files are distributed. Research credits: Gh0stblade and Petrgold's original Rabbids Noesis importer; SnowplowCLI and Switch Toolbox for archive-format references. This modern importer is independently implemented; the earlier legacy importer and research remain in the separate development bundle.

## Install

Zip the `io_snowdrop/` folder (with the folder itself at the archive root). Install from Disk in Blender 4.5+ Preferences → Add-ons. Enable Snowdrop Blender Tools. File → Import → Snowdrop Character (.mmb). Select matching body and hair in the same file browser selection to create a shared armature; exact duplicate sections across files are suppressed by default (disable Deduplicate identical sections to preserve both). models with differing skeletons must be imported separately. Select logical LOD 0 for highest detail. Logical mode (default) selects each section's physical record using the eight-entry packed map; an unmapped section is omitted and recorded in the collection selection report. An all-unmapped selection is rejected. Physical mode retains the previous physical-record selection and clamping for research. Default orientation is Y-up to Z-up; source axes can be retained. Each source UV channel becomes one Blender UV layer with coordinates (U, 1-V), matching the top-down texture convention observed in Rayman. No duplicate UV layers or material-node flip. Visual parity is unverified.

The armature represents the neutral mesh bind space, using inverse-bind pivots and rigidized bases. Source affine bind matrices and local transforms remain available on bones. Non-palette bones use embedded skeleton transforms. Native Snowdrop default pose, scaled/sheared rest transforms, facial corrective drivers, animation and morph textures are not implemented. Shape keys use experimental direct half4.xyz deltas; disable them in the importer if desired.

## Materials

A Principled BSDF material is created per mesh. Select a directory containing extracted textures. Rayman 01 head, teeth, tongue and eyeballs use the body diffuse atlas; clothes use the clothing diffuse atlas. Actual UV triangle overlays support these assignments. Hair, helicopter hair and eyebrows use an approximate constant tint and the alpha of rayman_01_hair_m.dds. Packed maps are retained as unconnected non-color image nodes. The helicopter mesh itself remains unassigned. All other assignments can be explicitly specified in `snowdrop_materials.json` in the texture directory, for example:

```json
{
  "msh_head": {"base_color": "raymanbody_d.dds", "normal": "head_normal.png"},
  "chr_rayman_01_rig_realtime:msh_clothes": {"base_color": "rayman_clothes_d.dds"}
}
```

Use already converted conventional RGB tangent-space normal maps and scalar roughness/metallic maps for the optional roles. Packed material and normal channels are not inferred. All twelve Rayman textures extracted and decoded to PNG from actual part 370. The STF2 texture tool below supports the verified highest-mip extraction. DDS filenames fall back to corresponding PNG files if no DDS match exists. Ambiguous/missing images are logged, and no arbitrary match is selected.

## Extract models from local archives

`python snowdrop_extract.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01_rig_realtime*.mmb' --report extraction.json`

The extractor uses libzstd (a system shared library); only observed WEST v43 codec 19 and raw chunks are supported. Install part filenames must be alongside the TOC or passed with `--archives`. The command extracts only matching models, never overwrites existing files, and reports missing parts.

## Validate

`python -m unittest discover -s tests -v`

`blender -b --factory-startup --python-exit-code 1 --python tests/blender_smoke.py`

Run these scripts locally; the automatic workflow has been removed. The previous synthetic Blender 4.5.0 test passed, but the current version has not been tested inside Blender. Real-character Blender validation is still outstanding. The standalone tests cover synthetic data, and the private local corpus was audited separately: 36/36 complete models decode all available physical LODs; 35/36 also produce rest frames. This includes realtime/worldmap Rayman, costume-shop body and hair, costume 04 and 12. Teensie Ride decodes all geometry but has conflicting per-mesh inverse binds. No asset binaries are included. No claim of real-character visual parity until the real model checks pass.

## STF2 textures (experimental)

The 12 Rayman 01 textures have validated metadata plans and all their highest mips are in install part 370. Only that archive is needed for this deliberately single-mip workflow. With libzstd and optional Pillow installed:

```sh
python -m pip install Pillow
python snowdrop_dds.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01/textures/*.dds' --allow-bc1 --png --report texture_report.json
```

Use `--inventory-only` to inspect the plans without archive data. Omit `--png` to retain the original compressed block data in a reconstructed DDS. BC1 is inferred for four textures; the flag explicitly enables those candidates. Legacy DXT1 headers do not retain an sRGB flag; set image color space by usage. BC4 and BC7 carry explicit DXGI IDs. No channel swizzles, packed-map interpretation, arrays or morph texture reconstruction. All twelve Rayman 01 actual highest mips have now decoded through Pillow at their declared dimensions. See [STF2 notes](research/stf2.md).

### Local character validation

`blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- body.mmb hair.mmb [texture_dir]`

For Rayman 01 realtime body and hair LOD0, this checks 10 unique sections (12 source sections), 250 bones, 42 shape keys, and evaluated rest/morph/skin coordinates. Local standalone tests: 95 passed. See [assembly notes](research/assembly.md) for actual data checks and the preserved corrective morph outlier.

For the detailed offline acceptance procedure, fixture hashes, numerical tolerances, and reporting requirements, see [Local Rayman acceptance](research/local_validation.md). The expanded character gate accepts `--report` and `--save-blend` after its positional arguments. No automated CI is used.

### Full original mip chains

With parts 318 and 370 available, omit --png and use --full-mips:

`python snowdrop_dds.py sdf.sdftoc extracted_dds --include '*chr_rayman_01/textures/*.dds' --allow-bc1 --full-mips --report full_mips.json`

All 12 Rayman textures and 138 mip levels decoded locally. The original compressed blocks are preserved. See [full-mip notes](research/full_mips.md). For the current Blender preview, PNG remains the most portable option.

## Prepare Rayman in one command

With libzstd and Pillow installed, and the local TOC plus archive parts 62, 237 and 370:

```sh
python prepare_rayman.py /path/to/sdf.sdftoc rayman_ready
```

Select both MMB files from the new folder in Blender; textures are discovered in that same folder. The preset extracts two exact models and twelve PNGs, including the four validated provisional BC1 formats, validates a shared skeleton and bind frames, and writes a SHA-256 manifest with geometry counts. It refuses an existing output directory and stages the output until validation succeeds. Full mip DDS extraction still uses part 318 separately. All 14 files matched the previous private fixture bundles byte-for-byte.

Important fix: core skeleton data is identical between realtime body and hair but their file-local auxiliary indices differ. Shared auxiliary records are checked by bone, not index. Both original auxiliary tables and index mappings are preserved in collection metadata. See [shared skeleton notes](research/shared_skeleton.md). Previous revisions rejected the actual body/hair pair at the overly strict equality check; use v0.19.0 or later for the local character gate. Native Blender validation remains pending; no CI.

## Import presentation

The importer selects the new rig, groups bones by source names for posing, and initially hides Rayman helicopter alternatives when normal hair is present. All geometry, hierarchy and morphs remain intact; Show helicopter alternatives overrides the visibility default. Image datablocks are reused within an import by resolved path and color space. Optional Pack textures embeds images in the blend file. No Blender runtime validation of this revision yet; local standalone tests passed.

MMB-01 non-GPU rigid skin is implemented: an index-only format-15 record carries one palette-local index and three zero bytes, with implicit unit weight. See [validation](research/mmb01_rigid_skin.md) and [implementation backlog](IMPLEMENTATION_BACKLOG.md).

MMB-02 extends index-only rigid skinning to the GPU deformation source stream, including inline morphs. See [validation](research/mmb02_gpu_rigid_skin.md).

MMB-03 corrects the non-GPU LOD count/map field widths. All 34 complete MMB24 models now decode at every physical LOD. Logical LOD selection remains a separate task. See [validation](research/mmb03_lod_header.md).

MMB-04 supports the observed MMB22 skeleton layout: parent indices without per-bone auxiliary indices or an auxiliary transform table. The shared weighted mesh decoder remains unchanged. Spikyhand body passes all four LODs. See [validation](research/mmb04_version22.md).

MMB-05 supports the observed MMB23 skeleton framing shared with MMB22. Squirrel's three mesh sections decode at all four physical LODs, including six-influence weights. All 36 complete corpus models now decode; secondary payloads and other documented format gaps remain open. See [validation](research/mmb05_version23.md).

MMB-06 inventories and checks all observed vertex descriptor schemas, including GPU primary output declarations. All 36 corpus models and 141 model-LOD results remain unchanged. See [vertex schema audit](research/mmb06_vertex_schema.md). Unknown formats or unexpected semantic/channel/stream declarations are rejected with descriptor offsets rather than silently ignored. Uninterpreted secondary payloads remain on the backlog.

MMB-07 implements logical LOD selection in the Blender importer and optional logical mode in the decoder (`decode(data, lod, lod_mode='logical', selection=report)`, where `report` is an empty list). Physical decoder mode remains the default for compatibility. All 288 model/logical-level combinations and 141 previous physical combinations were verified locally. Runtime distance thresholds and the precise engine policy for unmapped entries remain unresolved. See [LOD mapping research](research/mmb07_logical_lod.md).

MMB-08 decodes the pre-geometry MMBP property directory, including per-channel UV bounds (BNDS) and oriented bounding boxes (BNDV). RTLO words and HRCC markers are structurally parsed, with runtime meaning unresolved. Typed source-space properties are available in mesh metadata; `headers(data, properties=report)` additionally exposes the directory layout. See [property block research](research/mmb08_property_blocks.md).

MMB-09 decodes the non-GPU secondary meshlet representation (clustered positions, packed triangles, exact skin/shading records). Primary geometry remains the Blender import source. The second meshlet descriptor array remains semantically unresolved. See [meshlet research](research/mmb09_meshlets.md).

MMB-10–12 decode the GPU triangle adjacency records, identify source bounds and aggregate offsets, provide a complete structural byte ledger, and convert stored tangent vectors/signs to Blender coordinate conventions. See [research](research/mmb10_12_gpu_layout_tangents.md). Unknown runtime fields remain tracked; no new native Blender run.

RIG-01/02 decode file-local auxiliary inverse reference matrices and implement exact affine hierarchy and per-mesh position skinning reference evaluation (`source_globals`, `skin_positions`). Blender retains the neutral bind-space rig, exposes decoded reference transforms, and does not claim runtime default-pose parity. See [rig research](research/rig01_02_reference_transforms.md).

Experimental opt-in Source pose rig mode uses affine source controls and distinct deform chains for per-mesh inverse binds. Neutral bind-space remains default. Four new reference tests and real Rayman algebra comparison passed; native Blender validation is required. Run `blender -b --python-exit-code 1 --python tests/blender_affine_gate.py -- body.mmb hair.mmb`. See [affine rig research](research/rig02_04_affine_plan.md).

ANIM-01 envelope reader and hierarchy-safe binding are available as `io_snowdrop.anim_container.parse`, `inspect_binding`, and `bind_locals`. 552 real Rayman-named clips pass envelope validation; 509 have structurally compatible skeletons (64 exact, 445 subsets). ACL decompression and Blender Actions are not implemented yet. See [animation research](research/anim01_binding.md).

ACL version-5 integer-frame reference decompression is available in `io_snowdrop.acl5`. Use `open_clip(parse(data))`, `sample(frame)` and `bound_locals(...)` for hierarchy-compatible source matrices. Observed variable-format ACL tracks only; Blender Actions, subframe playback, root-motion policy and native cross-check remain pending. See [ACL research](research/anim02_acl5.md).

ANIM-03: import the MMB character using **Source pose (experimental)**, select its armature, then File > Import > Snowdrop Animation (.anim). Reimport earlier source-pose rigs to add explicit control metadata. Actions use source sample times mapped to current scene FPS, hemisphere-continuous quaternion curves and embedded defaults for missing controls. Root translation/rotation is retained, not extracted. Native Blender evaluation remains unverified; see [Action research and gate](research/anim03_actions.md).

DOC-01/MORPH-03: `io_snowdrop.bv2.decode` reconstructs bounded BV2 documents with shared object references, typed raw records and a table view. `graph_bindings.blend_bindings` extracts native model/mesh shape lists and incoming pin connections without executing graphs. 546 real documents pass; 48 Rayman binding nodes contain 690 shape inputs. Driver compounds and runtime semantics remain unresolved. See [BV2 and morph binding research](research/doc01_morph03_bv2.md).

Native default Rayman facial and material bindings can now be traced with `native_bindings.associations`. 42 shape inputs (37 driven, five constant), ten shader assignments and 28 texture pins recovered. `material_channels` provides the confirmed source AG normal/B AO and hair RGBA decoders. Blender driver/shader integration remains pending. See [native graph research](research/morph03_mat01_native_bindings.md).

Optional native visuals graph import: extract the selected `.mcompoundnode` and its five matching `.mshadergraph` files, placing the shadergraph files beside the visuals graph. In the MMB import operator set **Native visuals graph (optional)** to that file and select the texture directory. Explicit graph materials replace guessed roles only in this mode; exact duplicate sections can share the verified binding. Original paths, source shader pin values and shape connections are retained as JSON metadata. The dry Principled conversion wires AG normals (V-flipped Y), confirmed roughness/metalness inputs, and an approximate root-to-tip hair blend/opacity. Hair AO, direction/depth effects, wetness, sheen, eye offset, original lighting and runtime facial drivers remain unconverted. See [native material plan](research/mat01_03_facial_stage.md). Native Blender test pending.

MORPH-03: **Native facial drivers (experimental)** optionally installs signed shape-key drivers on the Source pose rig using the selected native visuals graph. Enable morphs, affine rig mode and the native graph input. Requires direct root-child facial controls with matching rigid rests. Standard simple driver expressions read pose channels; no custom runtime script/handler. Candidate source XYZ Euler/radian and mirror selector conventions are not game-validated. Run the native gate in [facial driver research](research/morph03_facial_drivers.md). Default remains disabled.

Native v0.35 acceptance (with local Codex fixes): 117 standalone tests, neutral/affine Rayman, affine Teensie Ride and eight animation clips pass. See [native validation report](research/local_validation_v035.md). Longer axis-aligned rest bones and rest/tangent gates carried forward; newer adapters require retesting. Eye height-map POM routes and scalar reference now exposed (`eye_surface`); not yet converted into Blender material nodes. See [eye surface research](research/eye_surface.md).

MAT-04: native hair graph tracing retains both local histogram compounds, strand-direction AG sampling (Z=0), UV transforms and separate AO UV set. Static hair UV transforms are converted to Blender convention; dynamic links are explicitly unresolved. Hair histogram bias and compact scalar encoding are not established; no guessed hair BRDF replacement. See [hair surface research](research/hair_surface.md). Local add-on and FBX round-trip report (v0.35-era): [FBX validation](research/local_fbx_validation.md). Native .blend remains authoritative; export one baked Action at a time. Facial drivers require separate bake/round-trip validation.
