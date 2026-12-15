# Snowdrop Blender Tools — v0.50.22

Experimental source-driven Blender importer and standalone SDF resource browser, developed against Rayman Legends Retold (also called Rayman Legend Untold in earlier research). No game assets are distributed.

## Install and update

Requires Blender 4.5 or newer. Download the repository, zip the **io_snowdrop/** directory (including its profiles subdirectory) at the archive root, then install that ZIP using Blender's Install from Disk and enable Snowdrop Blender Tools. Restart Blender after updating.

The extractor and Blender addon are separate applications. Updating the repository or extractor does **not** update the installed Blender addon. Update both from the same repository revision. The current addon version is 0.50.23.

## Import a character

1. On Windows, run `launch_extractor.cmd`. The launcher uses a private user-local Python environment and installs Qt Essentials and Pillow, plus a Zstandard wheel only on Python below 3.14. Python 3.14+ is preferred.
2. Open the game's local `sdf.sdftoc` in the extractor. Browse/search characters, double-click the main character or choose an explicit model variant, review the related files and extract to a writable folder. Existing identical exports are verified and reused.
3. In Blender, choose **File > Import > Snowdrop Character (.mmb)**. Select the main model and compatible hair/clothes files only. Do not combine unrelated costume-shop variants.
4. Logical LOD 0 selects the highest mapped detail. Source pose and compatible skeleton merging are the default character import settings. Select body, hair and clothes together. Compatible skeleton merging matches names and parent identities, preserves file-local bind data, and resolves differing local transforms only when geometry-dependent owners agree. Use the compensated source pose option for Barbara scale comparisons; the engine inheritance semantics remain unresolved.
5. Set the texture directory to the extracted character textures, and optionally supply the native visuals graph and extracted resource root. Generic material matching is incomplete. Disable Legacy preview for assets outside the original Rayman 01 profile.

[Extractor guide](docs/EXTRACTOR.md) · [Import and validation workflow](docs/WORKFLOW.md)

## Capabilities and limits

| Area | Current implementation |
|---|---|
| Meshes | Observed MMB22–24 layouts; static/rigid/skinned geometry, cloth geometry, float/quantized attributes, up to four color layers, selected LOD; MMB20 header and primary support with incomplete samples |
| Rigs | Neutral bind and affine source pose, compatible subset remapping, per-bind deformation; not arbitrary retargeting |
| Materials and morphs | Native graph-driven associations for observed routes, inline morphs, opt-in facial drivers; partial shader fidelity and automatic association |
| Animations | Observed ANIM/ACL5 skeletal playback; source-only records and animation systems; not game state-machine execution |
| Archives | WEST v43, raw and codec 19 chunks, observed STF2 DDS reconstruction, named character browsing and candidate dependencies |
| Source inspection | MMB selected-LOD snapshots, ANIM, BV2 graph, Juice, animation systems, SANI and PHYS envelopes; persistent resource database |
| Not supported | Earlier Rabbids MMB9–12/BVM conversion, full environment assembly, cloth simulation, full Havok decoding, arbitrary Snowdrop variants |

Source inspection is distinct from native object conversion. The optional SQLite store retains original resource bytes and decoded records; the Blender database-record operator inspects them but does not yet convert models directly from the database.

## Validation status

The [v0.49 native acceptance report](research/local_validation_v049.md) records 185 standalone tests OK (one skipped), native mesh/rig/action/facial gates, five source save/reopen gates, database import and 139/139 headless extractions. It predates the v0.50 mesh expansion.

Newer primary geometry research covers 569 available first-chunk headers, 3,925 available non-GPU primary records, and additional complete Barbara and Rayman 11 samples. A user reports successful Rayman 11 import after updating the addon (the old `invalid optional flag` error was fixed in v0.50.1). This is practical acceptance, not a complete latest-revision regression. MMB20 complete payloads and float-primary meshlet layouts remain unverified.

Keep original assets outside the repository. Run the existing lightweight standalone suite and targeted Blender checks on local real assets when relevant code changes; see [workflow](docs/WORKFLOW.md). No mandatory exhaustive fixture matrix or generated game-data corpus.

## Development

- [Architecture and extension contract](docs/ARCHITECTURE.md)
- [Format reference](docs/FORMATS.md)
- [Resource database](docs/RESOURCE_DATABASE.md)
- [Active backlog](IMPLEMENTATION_BACKLOG.md)
- [Documentation index](docs/README.md) and [research history](research/)

Preserve source data before conversion. Keep the master .blend and extracted inputs; FBX is an interchange format, not an authoritative source archive.

Research credits: Gh0stblade and Petrgold's original Rabbids Noesis importer; SnowplowCLI and Switch Toolbox for archive references. The modern importer is independently implemented.

## Experimental Blender archive browser

The new **File > Import > Snowdrop Asset Browser (SDF)** dialog uses the same backend as the standalone extractor. It needs a Zstandard decoder inside Blender. A local Windows x64 / Blender 4.5 extension build helper is documented in [the browser guide](docs/BLENDER_BROWSER.md). This prototype is not yet native-tested; ordinary extracted-file import and the standalone extractor remain available.

### Automatic native materials

See [Automatic material discovery](research/automatic_material_discovery_v05011.md) for archive-browser and extracted-model workflows, diagnostics and validation.

### Native surface previews (0.50.12)

See [surface preview research and validation](research/character_surface_preview_v05012.md). Alpha, SSS, hair and eye preview routes are source-aware but are not original shader parity.

### Optional eye parallax and Fresnel coverage (0.50.13)

See [eye parallax and Fresnel previews](research/eye_parallax_fresnel_v05013.md). Eye parallax is opt-in because the original engine environment multiplier is unknown.

### BV2 scalar storage (0.50.15)

See [signed scalar storage and histogram validation](research/bv2_signed_scalar_storage_v05015.md).

### Material milestone closure (0.50.16)

See [material closure and validation](research/material_closure_v05016.md). Next: conservative skeleton union and source-driven character assembly.

### Rayman hub animation hierarchy (0.50.17)

See [hub animation compatibility and morph defaults](research/rayman_hub_hierarchy_v05017.md). Morph creation is opt-in in both Blender import dialogs. For ancestor-detached co-op hub animations, import a separate Source pose rig using the Animation hierarchy override (ANIM) option.

### Rig precision and corrective morphs (0.50.19)

Source-pose imports automatically retry with precision-safe rigid rest frames if the native pose gate fails. Raw CORR_ targets are separately opt-in when importing morphs. See [Betilla and Rayman investigation](research/betilla_rayman_hotfix_v05019.md).

### Skeleton union (0.50.20)

Select related body and accessory MMBs together with Merge compatible skeletons enabled and Source pose or Automatic rig mode. Missing compatible bone branches are included in the shared rig. Automatic assembly discovery is a separate milestone. See [skeleton union](research/skeleton_union_v05020.md).

### Source assembly review (0.50.21)

Model groups and localized costume definitions now expose explicit source-graph assembly choices in Review. Choose a graph or costume gear collection and click Select referenced models. The selected dependency closure and material graphs are scoped to that choice; named skeleton-controlled props remain unchecked. Check unresolved visibility alternatives manually; incomplete core assemblies cannot be selected as a whole. All raw MMB choices remain available. See [assembly review](research/assembly_review_v05021.md).

### Readable materials and animation discovery (0.50.22)

Newly imported materials are automatically laid out in labeled frames. Packed AG normal/strand decoding and optional eye parallax are editable shader groups. Enter groups with Tab in the Shader Editor; image textures and the Principled shader remain at the material level. Reimport older materials to use the new layout. In the SDF animation browser, select a Source pose armature, search for clips and choose Analyze matching clips. The Compatible and Needs attention filters distinguish direct, reference-projected, alternate-hierarchy, unsupported and missing candidates. Analyzed results are tied to the exact query and source rig. Analysis is bounded and does not bake every sample. Optional Fit scene range to Action adjusts the timeline when activating an imported Action. See [validation](research/material_layout_animation_catalog_v05022.md).

### Rig-bound Action library (0.50.23)

Select a source-pose armature and open Snowdrop Action Library from File > Import or Previously imported Actions in the animation browser. It lists Actions baked for the exact same rig, including equivalent reimports. Earlier Actions must be reimported to register their bake identity. See [native validation](research/action_library_candidate.md).
