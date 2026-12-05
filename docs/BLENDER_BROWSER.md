# Proposed Blender-native resource browser

Status: design only, not implemented. The existing standalone extractor remains supported. Goal: let a user select a game installation and a character inside Blender, then import it without manually opening another program or locating extracted filenames.

## Reuse the headless backend

The archive reader, texture reconstruction, catalogue, character grouping and resource planner already work without Qt or bpy. Today several of these modules live at repository root, while the installable addon contains only io_snowdrop/. Move the shared implementation into the package using relative imports, keep the standalone CLI/Qt entry points as thin consumers, and avoid copying format logic. Use one set of source resource identities, dependency candidates and safe extraction rules.

Blender 4.5 bundles Python 3.11, so the current stdlib compression.zstd path is unavailable there. For direct SDF reads, ship an appropriate zstandard wheel with the addon or explicitly use an available supported native library; no runtime pip or system-Python assumption. DDS reconstruction itself does not require Pillow; keep PNG optional. Check the actual packaged addon on Windows before claiming this path works.

## First usable UI

Use a native bpy panel/dialog with a searchable UIList: game TOC, archive root, writable local cache path, grouped characters, model variants and availability; a single Import Character action for the selected main model family. Retain explicit variant selection and missing-resource diagnostics. Existing name-based defaults are suggestions, not proof of skeleton compatibility.

Keep catalogue data in an addon session/cache rather than storing a million resource entries in the .blend. For long operations, avoid touching bpy from worker threads. Prefer a helper process for expensive archive indexing and extraction, polled by a modal operator/timer; perform Blender conversion on the main thread. A first prototype can be simpler and synchronous only if its limitations are explicit.

Use the existing planner and verified extraction backend to populate a persistent user-writable cache and pass selected model paths to import_models with automatic rig mode and compatible skeletons. Resolve texture folder and native visuals graph only when association is unambiguous, using the existing resource-root contract. Avoid treating every related model as part of the selected character. Files retained in the cache must remain accessible for texture links unless packed. Do not delete an arbitrary cache/output directory on unload.

## Native Asset Browser integration

The built-in Asset Browser indexes Blender datablocks marked as assets in .blend libraries. A normal Python addon can add panels/operators and generate local asset libraries; it does not get a general-purpose arbitrary SDF catalogue provider through the documented asset-library API. Do not generate thousands of .blend placeholders or fake assets just to expose search results.

If desired later, offer "Mark imported character as asset" or save a generated local .blend asset library on demand, with thumbnails only for actual imported assets. This is separate from browsing original SDF resources. No eager materialization of the whole catalogue.

References: [Blender 4.5 UIList API](https://docs.blender.org/api/4.5/bpy.types.UIList.html), [Asset Libraries](https://docs.blender.org/manual/en/4.5/files/asset_libraries/introduction.html).

## Acceptance

One version-matched addon package; load a real local TOC; search and select one character; import main model with relevant textures, no Qt window and no automatic pip; reimport using verified cache; report missing model chunks and incompatible variants clearly. Smoke registration/unregistration and one real Windows Blender sample are enough for initial acceptance. No game data shipped; no all-LOD or runtime graph changes.
