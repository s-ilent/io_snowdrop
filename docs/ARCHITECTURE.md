# Source-first architecture and extension contract

A native Blender object is a conversion product, not the source of truth. A new resource or format is decoded before a Blender consumer is written. Character names may occur in compatibility data or private test fixtures; format readers and native association logic must not select a parser or invent material/driver behavior based on those names.

## Layers

1. **Resource I/O** — local archive inventory and extraction, paths, hashes, explicit missing chunks. No archive extraction inside Blender import.
2. **Source decoding** — MMB/ANIM/ACL/BV2 and texture readers with format-specific bounds and exact fields. Preserve raw unknown values where framed; report unsupported layouts. Do not replace original data with preview meshes or shader guesses.
3. **Association** — graph records, model and mesh identity, shader input declarations, hierarchy and pin connections. No filename-only mesh guess. Flattened local resource basenames must be unambiguous; duplicate sections may share bindings only after exact geometry, morph, palette and LOD comparison.
4. **Conversion plans** — material roles, affine rig, animation channels, facial arithmetic. Capability-specific conversion can be incomplete while source ingestion succeeds. Unsupported/dynamic values remain metadata; no implicit execution of game graphs.
5. **Blender adapters** — create meshes, armatures, Actions, material nodes and optional drivers. A successful conversion is not proof of game-equivalent rendering. Native numerical acceptance is separate.

## Persistence contract (v0.42)

When a native visuals graph is selected, `SourceDocuments` captures the selected BV2 document and each referenced adjacent shadergraph. Each entry is keyed by its native resource path (visuals uses key 'visuals'), records local path, status, size and SHA-256 when read. Decoded entries retain dictionary strings and flags, record index, tag and original unpacked u32 words, root reference, flagged count and word count. This avoids losing shared reference identity or unresolved scalars during traversal. The importer writes a JSON Text datablock with fake user, linked by collection property `snowdrop_source_document_text`. It can be inspected in Blender's Text Editor or exported without parsing generated node trees. Missing/unsupported entries have diagnostics, not fabricated records. Material pin plans and facial binding lists remain on the corresponding datablocks/objects. Source archive and conversion diagnostics are independent. Explicitly requested facial driver installation can still fail if its contract cannot be met.

This is not yet a complete resource database: MMB ingestion still decodes selected LOD geometry plus header metadata; not all raw vertex streams/unsupported variants are persisted. ANIM samples are decoded for Actions, not archived as every original compressed track in the blend. Texture source files, unsupported BV2 bytes, recursive external compounds and unselected archive resources are not embedded by this step. Keep original extracted files. Future source archive extension should add typed mesh/animation records and dependency manifests independently of Blender output, not add preview-only parsers.

## Preview policy

`io_snowdrop/profiles/legacy_rayman.json` is compatibility data, not native semantics. Its material lookup uses a model substring and exact mesh names. Alternate visibility requires a specified section to exist; bone categories match ordered exact/prefix/suffix/contains/parent rules. These are presentation-only and do not alter source rig, topology or native graph. No native graph + legacy preview enabled uses the bundled profile. Native graph mode defaults to no profile (all source sections visible), unless a custom profile is explicitly supplied. Generic import without legacy preview has no guessed materials or categories. Explicit local `snowdrop_materials.json` mappings override profile defaults; successfully bound native graph materials take priority. New characters can supply their own profile without editing Python. Example:

```json
{"schema":1,"rules":[{"model_contains":"example","materials":{"mesh":{"base_color":"color.dds"}},"alternates":[{"when_present":"normal","meshes":["alternate"],"label":"Alternate"}]}]}
```

The graph-to-material converter still recognizes observed shader families and operator routes; unknown shaders are not yet generically executable. A missing adjacent shadergraph preserves the raw pin records and texture references without assigning guessed names. Record unsupported semantics in the backlog, with actual evidence.

## Acceptance

Add source fixtures/tests for format changes, preserve earlier geometry/weight/timing invariants, check native evaluation with existing Blender gates. Do not modify parser or tolerances merely to make a preview pass. Record test scope, revision, input hashes, measured errors and failures. No CI or proprietary asset commits.

## Selected-model persistence (v0.43 candidate)

`decode(..., source={})` optionally fills a `snowdrop.mmb.source/1` snapshot without changing the returned bones, auxiliary bytes or meshes. The snapshot retains file-local identity, source SHA-256, skeleton and auxiliary records, section indices, descriptors and header fields, selected source-space geometry and exact base64 pregeometry and selected primary/secondary spans. Duplicate names are distinguished by section ordinal and input file; capture precedes assembly, deduplication, axis/rig conversion and optional morph creation. Other LOD payloads are explicitly deferred; header counts/maps remain. It is not a complete raw-file archive. Unsupported models still fail decoding; do not claim successful source persistence for them. The Blender adapter links one fake-user Text per input via collection JSON property `snowdrop_source_model_texts`; existing cleanup owns these texts. Source JSON is intentionally inspectable rather than compact; real fixture snapshots total about 22 MB prior to blend compression (older parser measurement). Native save/reopen and resource impact are pending.

## ANIM persistence (v0.44 candidate)

`animation_source.capture(raw)` returns `snowdrop.anim.source/1` with complete original bytes in base64, size and SHA-256. The outer envelope stores file-local bone indices, parents, names, types, three track selector arrays, timing, allocation hint and opaque word, plus raw PART suffix. Supported ACL5 stores default/constant/varying track states in source R/T/S order, vectors or clip ranges, segment bounds, bit rates, exact range and packed sample bytes. The original file is byte-exact recoverable regardless of codec support. No rig or Action is required, and no expanded per-frame matrix arrays are stored. Statuses distinguish raw-only, envelope decoded and ACL records decoded; the strict reader's diagnostic is kept. ACL record decoding is not validation of all samples. Source-only menu entry writes a fake-user Text datablock. Successful Action imports link their source Text via `snowdrop_source_animation_text`; failure removes any Text created by that transaction. No source-only object conversion or animation-system dependency interpretation yet. Native save/reopen acceptance pending.
