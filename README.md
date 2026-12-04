# Snowdrop Blender Tools — v0.50.1 (experimental)

A source-driven character importer for the observed modern Snowdrop MMB22–24 formats, developed against Rayman Legend Untold. The addon imports extracted assets; no game assets are distributed.

## Install and use

- Zip `io_snowdrop/` (including its `profiles/` directory) at the archive root; install from Disk in Blender 4.5+ and enable.
- File → Import → Snowdrop Character (.mmb). Select extracted model files; matching body and hair together make one shared rig. Logical LOD 0 selects the highest mapped detail.
- Choose **Neutral bind** for the original editable bind rig, or **Source pose (experimental)** for affine skinning and animation. File → Import → Snowdrop Animation (.anim) requires a selected source-pose rig.
- Supply a texture directory, or put the textures beside the model. Provide a **Native visuals graph** (.mcompoundnode) and adjacent matching .mshadergraph files to use native associations. Missing shader graphs are reported; source graph data is retained independently of conversion.
- For the observed Rayman facial rig only, opt in to **Native facial drivers (experimental)** with morphs, native graph and source-pose rig. Driver conventions still require validation against the game.

Without a native graph, the built-in legacy preview reproduces the previous Rayman fallback. It is a data file, not format logic. Disable **Legacy preview** for generic import, or supply an explicit custom JSON preview profile. Native graph imports do not automatically use the legacy profile; unmatched geometry is not silently hidden. Texture overrides can be supplied as `snowdrop_materials.json`.

## Documentation

- [Documentation index](docs/README.md) — where to find canonical descriptions and original evidence.
- [Format reference](docs/FORMATS.md) — supported binary structures, evidence and unresolved fields.
- [Architecture and extension contract](docs/ARCHITECTURE.md) — source documents, typed data, binding, conversion and preview policy.
- [Extraction and local validation](docs/WORKFLOW.md) — preparation, Blender gates, FBX limitations.
- [Implementation backlog](IMPLEMENTATION_BACKLOG.md) — tracked gaps and next tasks.
- [Research history](research/) — detailed chronological measurements and hypotheses. Historical version statements describe their own baseline, not the current addon.

## Status

Native v0.49 (46db5e6): neutral and affine Rayman, affine Teensie Ride, facial drivers, all five source save/reopen gates and the resource database record import pass. See the [v0.49 acceptance record](research/local_validation_v049.md). Source records are written in bounded JSON lines because Blender's text write degrades quadratically with line length; a single compact line stalled real character imports. The earlier v0.35 + fixes run passed neutral/affine Rayman, Teensie Ride and eight skeletal animation clips (503 samples, max vertex error 3.42e-5), and the [v0.42 record](research/local_validation_v042.md) covers that revision. No CI.

No CI. No game binaries committed. Preserve the original files and the master .blend; FBX is an interchange format, not the authoritative source archive.

Research credits: Gh0stblade and Petrgold's original Rabbids Noesis importer; SnowplowCLI and Switch Toolbox for archive references. The modern importer is independently implemented.

Selected-LOD MMB source snapshots are now written per input file, before deduplication or Blender transforms. All-LOD ingestion is explicitly deferred. Native save/reopen acceptance pending.

Animation Source (.anim) imports exact original bytes and typed ANIM/ACL records without a rig; Action imports link a persistent source Text. Unsupported codecs are archived with diagnostic, not converted.

Snowdrop Graph Source (BV2) recursively archives graph documents from a selected extracted resource root without creating scene objects. Character import optionally uses that root for exact shadergraph paths and persists the dependency manifest. The old adjacent-shader workflow is retained when no root is specified.

Snowdrop Juice Source (.juice) preserves original bytes, ordered nested statements, lexical values, source locations and include/path candidates. No Fruit schema execution or scene conversion. The available Juice corpus was structurally decoded (159 distinct payloads across 29,714 resources); other dialects are not claimed. Native v0.42 acceptance has since been reported, including facial gate; candidate stack remains unvalidated in Blender.

Snowdrop Animation System Source imports .manimsys, .manimsubsys and .serveranim as persistent source archives. BV2 graph node and edge indices are preserved, and SANI v2 constant/sampled transform channels are decoded. No state-machine or root-motion execution. All 2,150 available files decoded in the isolated audit; native candidate gates pending.

Snowdrop Physics Source (.mphys) archives PHYS outer records and embedded Havok SDK 20230200 framing. Convex planes and bounds are preserved; Havok DATA internals remain opaque. ResourceInventory supports explicit unique casefold matching without rewriting source identities. Candidate native acceptance pending.

## Standalone SDF extractor

Double-click `launch_extractor.cmd` on Windows (Python 3.10+; preferably 3.14+; first launch installs Qt Essentials and Pillow only, plus a Zstandard wheel on Python 3.10–3.13), or install `requirements-extractor.txt` and run `python sdf_browser.py`. Browse the TOC, search and select models, review related resources and missing parts, and extract to an ordinary directory. See [extractor workflow](docs/EXTRACTOR.md). Qt acceptance pending.

## Unified resource database

The Qt extractor builds `snowdrop-resources.sqlite3` by default, preserving native path identity, source bytes, typed decoder views, dependency candidates and extraction plans. Blender can inspect a resource via Snowdrop Database Record (.sqlite3). See [database workflow and contract](docs/RESOURCE_DATABASE.md). Native acceptance remains pending.

## Additional mesh layouts and Barbara assembly

The observed static, float-UV, UV-less and non-GPU u32 index layouts, GPU cloth flags, and flag-0 skinned meshlet layout are now handled. Automatic rig mode uses neutral bind when possible, otherwise the source-pose rig. **Merge compatible skeleton subsets** accepts only matching parent names and roundoff-equivalent local/auxiliary transforms. Import Barbara's three realtime files together; import costume-shop variants separately. Native Barbara gate pending; see [sample research](research/barbara_mesh_v050.md).

Additional mesh decoding: up to four source vertex color channels, float position/normal/tangent layouts, static flag0 meshlet framing, and observed MMB20 header/primary geometry. Complete MMB20 samples and float-primary meshlet data are missing; native validation pending.

The extractor defaults to grouped character browsing with name search, model-variant selection and paginated raw file views. See [extractor workflow](docs/EXTRACTOR.md#easier-asset-browsing).
