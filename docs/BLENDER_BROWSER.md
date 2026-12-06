# Proposed Blender-native resource browser

Status: first native dialog implemented, awaiting Blender acceptance. The shared backend now resides in the addon package. Localization, costumes and TOC map aliases are available as browser views. The existing standalone extractor remains supported. Goal: let a user select a game installation and a character inside Blender, then import it without manually opening another program or locating extracted filenames.

## Reuse the headless backend

The archive reader, texture reconstruction, catalogue, character grouping and resource planner already work without Qt or bpy. Today several of these modules live at repository root, while the installable addon contains only io_snowdrop/. Move the shared implementation into the package using relative imports, keep the standalone CLI/Qt entry points as thin consumers, and avoid copying format logic. Use one set of source resource identities, dependency candidates and safe extraction rules.

Blender 4.5 bundles Python 3.11, so the current stdlib compression.zstd path is unavailable there. For direct SDF reads, ship an appropriate zstandard wheel with the addon or explicitly use an available supported native library; no runtime pip or system-Python assumption. DDS reconstruction itself does not require Pillow; keep PNG optional. Check the actual packaged addon on Windows before claiming this path works.

## First usable UI: full native operator dialog

Use File > Import > Snowdrop Asset Browser as the primary entry point. A wide custom operator dialog via WindowManager.invoke_props_dialog and native UILayout/UIList is preferable to a sidebar-only design. The sidebar may provide a shortcut. Blender's existing file selector can select the TOC or cache location; it is not a virtual archive file provider. Separate Blender windows still use built-in editor types; do not implement a custom editor or a hand-drawn GUI framework.

Provide multiple views of the same catalogue, not a separate simplified database:

- Assets/characters: named groups, graph/gear associations where verified, explicit variant choices, thumbnails if an actual indexed portrait can be associated.
- Folders: original native directory hierarchy with breadcrumbs and filterable entries.
- All resources: searchable native paths, format and availability filters, pagination or bounded results.
- Selection/details: exact native identity, archive parts, resource type, dependencies and missing data; distinguish candidate associations from verified ones. Import only formats with implemented conversion, offer source inspection or extraction for others.

Keep the full raw resource view accessible without hiding unsupported or unclassified entries. Character grouping is a convenience, not a claim about the game's asset ontology. Search both display aliases and native paths. Preserve selection when switching views where possible.

Use the existing planner and verified extraction backend to populate a persistent user-writable cache and pass selected model paths to import_models with automatic rig mode and compatible skeletons. Resolve texture folder and native visuals graph only when association is unambiguous, using the existing resource-root contract. Avoid treating every related model as part of the selected character. Files retained in the cache must remain accessible for texture links unless packed. Do not delete an arbitrary cache/output directory on unload.

Keep catalogue data in an addon session/cache rather than storing a million resource entries in the .blend. For long operations, avoid touching bpy from worker threads. Prefer a helper process for expensive archive indexing and extraction, polled by a modal operator/timer; perform Blender conversion on the main thread. A first prototype can be simpler and synchronous only if its limitations are explicit.

## Display names: source-backed aliases

A TOC-only inventory and targeted local archive inspection on 5 December 2026 found:

- 37 .locpack resources, all in sdf-A-0068.sdfdata. The shared characters.locpack is only 1,821 raw bytes; english/menus.locpack is 198,867 bytes. Part 68 has now been supplied and all packages decoded (see below).
- steambot/rl/bundle/enginedata/localisation/localisation.loc8, 2,757,896 raw bytes, part 70. Its relationship to the modern costume roster is not established.
- 75 DDS paths under steambot/baked/ui/textures/shop/portrait/, including descriptive character/costume names. Examples include barbarabaguette, barbamazon and betillathefairy. Names alone do not establish a numbered model mapping.
- 1,218 _mapname_*.txt paths in baked map directories, suggesting a cheap GUID-to-authored-map-name index directly from the TOC.
- Available gear graphs in part 16 contain explicit references: skn_rayman_11.mgraphobject includes the exact main MMB path and six head/clothes DDS paths; the separate shop graph includes both main and shop MMB paths. skn_barbara_01.mgraphobject references chr_barbara_01_visuals.mcompoundnode. These are observed path strings, not proof of every runtime binding; do not auto-select both Rayman rigs.

First investigate localization and shop/gear associations using small relevant resources, not the engine binary. Part 68 is the best next sample (localization packs and relevant Juice/Fruit resources). Use the existing BV2 reader and candidate graph traversal for cross-references. A display label is metadata with provenance and locale, never a replacement for native path identity. If no reliable name mapping exists, use the native folder/file label; optional user alias tables are acceptable. Do not invent numeric-to-character associations or block browser work on localization decoding.

## Part 68 results and next naming data

All 37 localization packages are UTF-8 CSV. Header rows specify kind and count; observed kinds 4/6/7 have widths 10/4/5 respectively. All 59,097 records parsed, and original bytes (5,416,362) round-trip exactly. The English menu contains GUID-keyed costume display names; characters.locpack contains only 18 dialogue speaker records, not the numbered costume roster. No numeric model mapping has been proven by localization alone.

A further TOC search found 79 actual .costume records in steambot/game system data/juice/costume/: 57 in part 74 and 22 in part 40. Named entries include costume_rayman_raymesis, costume_rayman_roocket and costume_barbara_amazonia. Their schemas costume.fruit and costumebundle.fruit are in part 40. Prioritize part 74, then part 40, to establish costume-to-gear/portrait/localization links. Inspect the resources before assigning a display name to a numbered rig.

The new locpack source decoder preserves original GUIDs, raw CSV field strings (including large integer identifiers) and original bytes. It is registered in the resource database. The map_aliases helper and Catalog.map_names expose all 1,218 unambiguous authored map markers from the existing TOC. Both are headless and intended for the eventual dialog; neither changes native identity or implies map conversion. No original localization files or strings table committed.

For the dialog: prefer a wide, resizable where supported, task-oriented native operator dialog over a dockable editor. Keep setup/cache controls compact, a persistent navigation/view/search state, a result list and selection details. Browsing and reviewing a selection should not execute import. Offer a deliberate import/extract/inspect action. Provide a raw resource mode even if the asset metadata is absent or wrong. Exact native paths remain copyable; show friendly labels beside them, not instead of them. No requirement for dockability, custom editor types, Qt in Blender or generated placeholder asset libraries.

## Native Asset Browser integration

The built-in Asset Browser indexes Blender datablocks marked as assets in .blend libraries. A normal Python addon can add panels/operators and generate local asset libraries; it does not get a general-purpose arbitrary SDF catalogue provider through the documented asset-library API. Do not generate thousands of .blend placeholders or fake assets just to expose search results.

If desired later, offer "Mark imported character as asset" or save a generated local .blend asset library on demand, with thumbnails only for actual imported assets. This is separate from browsing original SDF resources. No eager materialization of the whole catalogue.

References: [WindowManager API](https://docs.blender.org/api/4.5/bpy.types.WindowManager.html), [Blender 4.5 UIList API](https://docs.blender.org/api/4.5/bpy.types.UIList.html), [Asset Libraries](https://docs.blender.org/manual/en/4.5/files/asset_libraries/introduction.html).

## Acceptance

One version-matched addon package; load a real local TOC; search and select one character; import main model with relevant textures, no Qt window and no automatic pip; reimport using verified cache; report missing model chunks and incompatible variants clearly. Smoke registration/unregistration and one real Windows Blender sample are enough for initial acceptance. No game data shipped; no all-LOD or runtime graph changes.

## Costume metadata resolved (5 December 2026)

Parts 74 and 40 supplied. All 79 observed costume definitions decoded by a small, targeted metadata reader, using the documented fields in costume.fruit; no general Fruit interpreter. All 79 name GUIDs join to English menus.locpack. 79 main and 73 shop gear references (145 distinct graph paths), all indexed and locally available in parts 15/16. 72 shop portrait references, all indexed. Some distinct costumes share a main gear graph: do not merge their identities or assume they represent different geometry.

Catalog.costumes exposes an optional named view using English localization where available, embedded source labels otherwise, and raw costume paths with diagnostics when metadata cannot be read. Main and shop gear paths remain separate; the existing graph planner can resolve candidate dependencies when an asset is selected. No static hardcoded name table, no exhaustive recursive indexing or automatic portrait decoding. This is sufficient naming work for the first browser; next focus on the native import dialog. See [real-corpus report](../research/costumes_part40_74.md).

## First implementation

File > Import > Snowdrop Asset Browser (SDF) opens a TOC selector on the first run, then a wide native dialog. Views: Costumes, Model groups, Maps, Folders, All resources. Search and extension filters, 100-row pages, exact native path and archive details. Open a folder via the confirmation button; go up or edit the folder path. Model groups with ambiguous main names can be browsed in Folders or given an exact model path. Review is a separate native dialog with available-resource checkboxes; graph candidates do not automatically include all model variants. Import uses existing MMB conversion; Extract writes ordinary files; Inspect active resource writes the existing source database reference Text. Cache is fingerprint-scoped under a user-selected directory. No automatic graph-to-material association, thumbnails, drag-and-drop or dockable editor. Initial catalogue indexing, search, planning and extraction are synchronous; large archives may block Blender temporarily. No Qt or Pillow requirement for DDS export. Requires a working Zstandard backend (compatible wheel, built-in module or libzstd). No automatic dependency install. Source addon and standalone CLI wrappers share the same implementation. Native UI and current checkout remain untested; do not claim ready-to-distribute Windows acceptance.

### Local Windows package

For Blender 4.5 on Windows x64 (CPython 3.11), obtain a compatible Zstandard wheel explicitly and build a local extension ZIP:

```powershell
py -3 -m pip download --only-binary=:all: --no-deps --platform win_amd64 --python-version 311 --implementation cp --abi cp311 zstandard -d wheels
py -3 build_browser_addon.py wheels/zstandard-<version>-cp311-cp311-win_amd64.whl
```

Use the actual downloaded filename. Install snowdrop-browser-0.50.2-win64.zip from Disk as a Blender extension. Remove/disable any previous legacy copy to avoid duplicate registrations. The helper packages the addon root, manifest and supplied wheel; it does not install Python packages, access the network, bundle game data or overwrite an existing output ZIP. This build target is limited to Blender 4.5 Windows x64; other Blender Python versions/platforms need matching wheels and package metadata. [Official Blender wheel packaging documentation](https://docs.blender.org/manual/en/4.5/advanced/extensions/python_wheels.html). Native install and runtime acceptance remain outstanding; the wheel itself is not committed.

First local check: load the existing game TOC, search Classic Rayman, review the main gear candidates, check the intended MMB and textures only, import; repeat via raw resource search; inspect a small source record; navigate an authored map folder. Check that cancel/close, re-open and disabling the addon do not leave unexpected modal dialogs or stale session state. Do not grow a synthetic fixture matrix.

### Final static review

Review dialogs are bound to the current session/generation; stale deferred dialog callbacks are discarded and pending timers are removed on addon unregister. Changing archive clears selection and filter state in one update. Exact native paths are copyable; invalid manually entered model paths are rejected. Incomplete suggested model families are left unchecked, and an unavailable costume association falls back to reviewing the raw definition. Generic browser imports disable the Rayman-specific legacy preview; existing ordinary file importer defaults are unchanged. Inspect reports database decoder errors rather than silently presenting a missing document. These are static review fixes; native modal behaviour still requires local Blender testing.

Version 0.50.2 identifies the browser candidate; the extension build helper reads its manifest version and output filename from bl_info. No release has been published. Explicit raw BVM selections default to extraction rather than conversion; selecting an arbitrary graph or texture does not default to model import just because MMB references appear in the review.

### Browsing and importing animations

Use File > Import > Browse Snowdrop Animations (SDF), or switch to the Animations view inside the browser. The dedicated shortcut suggests a character-name search from the active imported armature or its child mesh; clear or change this search at any time. Format choices include ANIM clips, animation systems, subsystems and server animation source. Select a clip to see sample count, rate, duration and source bone count. When a supported source-pose rig is active, the selected clip is checked against its exact source bone names and parents; a name match alone is never compatibility proof.

Source pose (animation-ready) is the default rig mode for both interactive model importers as of 0.50.6. Neutral bind and Automatic (prefer neutral bind) remain explicit alternatives, but a neutral-bind result cannot receive imported Actions; reimport that model in Source pose mode. Select the clip, Open / Review, Import animation; choose the target armature, start frame and whether to activate the Action. Only the active clip is extracted and passed to the existing Action importer. Source inspection and ordinary extraction remain available. Animation system/subsystem/server animation selections default to Inspect, not conversion to a runtime animator. No batch conversion, automatic retargeting, or new decoder. Existing strict source binding is preserved.

Actual TOC: 5,486 ANIM clips, 2,541 server animations, 320 animation systems and 68 subsystems. The original Classic Rayman skeleton contains 210 bones; sampled standard Rayman clips have 239–250 source bones and are rejected by the current strict binder (37–48 extra source bones; no observed parent conflicts in the four sampled clips). A family name filter is deliberately only a search hint. Native dialog testing pending.

### Automatic costume-compatible animation binding

Direct skeleton binding is attempted first, without reading any reference MMB. If the clip has additional source bones but the shared parent hierarchy agrees, the importer resolves the conventional base model from the target character's source paths. The archive browser looks up a unique indexed base-model filename; the ordinary ANIM importer checks adjacent extracted files and the conventional sibling character rig directory, then an already-open archive session if no local reference exists. If automatic lookup cannot resolve a valid reference, use the optional reference override (native MMB path in the archive browser, file path for extracted clips). For Classic Rayman the reference is steambot/baked/art/characters/chr_rayman_01/rig/chr_rayman_01_rig_realtime.mmb.

A filename is only a lookup hint. The clip must bind strictly to the reference model, and shared target/reference parent identities must match. Shared reference locals must match within 1e-5; differing leaf controls are deliberately left at costume defaults, differing non-leaf controls reject the projection. Unmatched target controls retain their own default locals. No eye aliases, scale compensation, arbitrary retargeting or relaxation of the planner's compatibility checks. Actions record the reference path/hash, excluded controls and binding mode. A reference override is ignored when direct binding succeeds. Source pose rigs are still required.

Validation: actual Classic Rayman running clip selected the conventional extracted reference automatically, baked 134 samples on 200 controls and retained 10 target defaults. Direct binding of the same clip to standard Rayman bypassed the resolver; missing and ambiguous local references rejected. Native Blender dialog and archive fallback execution remain untested in this pass. No decoder or ActionPlan changes.

### Optional topology reconstruction (0.50.5)

Both the ordinary MMB file importer and the archive browser's Import MMB review expose **Reconstruct connected topology**, enabled by default. Disable it to preserve each selected section's source render vertex count and indexing (the ordinary coordinate conversion and corresponding winding permutation still apply). This option affects only within-section seam reconstruction; section deduplication is a separate setting. UVs, source tangents and signs, source-index attributes and packed-normal tangent-frame correction are maintained in both modes. Original source records and snapshots are unchanged. The collection and imported meshes record the requested setting; each mesh also records the actual number of joined boundary edges. Reimport to change the topology of a previously imported mesh. The existing Blender character gate accepts `--keep-render-topology` to exercise the disabled path, including the same normal-map, rig and morph checks.

### Animation-ready default (0.50.6)

A user report showed a successful `bind rig; 0 import diagnostics` model import followed by an Action import rejection. Both interactive model import operators now default to Source pose, rather than automatically preferring neutral bind. Explicit neutral-bind and automatic modes and the Python `import_models` API default retain their previous behavior. Action import reports a specific reimport instruction for a neutral-bind rig instead of suggesting an addon-version problem, and accepts selection of an imported mesh parented to the armature as well as the armature itself. Existing rigs are not converted in place. Native smoke assertions cover the registered defaults, target diagnostic and mesh-parent selection; native testing of this revision remains pending.
