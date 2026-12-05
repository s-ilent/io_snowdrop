# Unified resource database (v0.49)

The Qt extractor creates or updates `snowdrop-resources.sqlite3` in the output directory when **Build resource database** is checked (default). Ordinary extracted files and the extraction manifest are still produced; unchecked preserves the previous workflow. One database is bound to the SHA-256 of the original TOC, so different game revisions cannot silently mix identities. Existing file/representation conflicts are never overwritten. An existing database can be extended by extracting a different resource selection into the same output directory; pre-existing ordinary extracted files are compared against fresh extraction bytes and reingested when identical; conflicts are never overwritten.

## Data contract

- `resources`: full native path identity, case-fold key, whether indexed/ingested, most recent plan status. Unindexed references stay placeholders, not canonical identities.
- `blobs`: exact extracted or derived representation bytes, deduplicated by SHA-256; reads verify the hash.
- `representations`: source vs reconstructed top/full DDS or converted PNG, with hash and first-ingestion provenance. Reconstructed textures are not claimed to be original complete SDF resources.
- `documents`: compressed JSON source records, cached by payload hash, extension, representation, decoder revision and decode options.
- `views`: resource-to-document association. Equal payloads may share a decoded document without merging resource identities.
- `edges`: original reference candidates and their record/dictionary/line evidence, including derived shadergraph sidecars. Reverse lookup uses exact target identities. Local casefold candidates are explicit and may not be globally unique; the extractor's full TOC remains the authority for resolution. Folder/name suggestions stay in the extraction plans, not semantic dependency edges.
- `plans`: complete extraction plan, including missing and unsupported paths. Plan status is historical, not a guarantee of present archive availability.

The registry delegates to the existing MMB, ANIM/ACL, BV2, animation graph, SANI, Juice, LOCpack and PHYS readers. Other source formats (including shader source and particles) are retained raw. Whole-file raw base64 is removed from decoded JSON because bytes are in the blob table; existing nested compressed track/span fields remain as decoded records. MMB stores the extracted original resource but decodes only the selected level (default logical LOD 0); no all-LOD ingestion/conversion is added. Unsupported formats and decoder errors retain their bytes. Decoder exceptions are reported separately and can be retried; raw recovery is not proof of successful semantic decoding.

## Blender

Choose File > Import > Snowdrop Database Record (.sqlite3), select the database and enter the exact native resource path plus representation. The reader opens SQLite read-only, verifies the payload hash and creates a persistent Text with decoded metadata and incoming/outgoing references. The raw blob remains in the external database: keep it alongside the blend. This is source inspection, not mesh/Action/material conversion; existing character import still uses ordinary files. No requirement for Qt or a separate database server in Blender.

## Python API

```python
from io_snowdrop.resource_database import ResourceDatabase
with ResourceDatabase("snowdrop-resources.sqlite3", readonly=True) as db:
    print(db.stats())
    for row in db.search("rayman", limit=30):
        print(row["path"], db.representations(row["path"]))
    # db.document(path), db.raw(path), db.outgoing(path), db.incoming(path)
```

A writer can use `put(path, raw, kind="source", options={})`; source bytes are committed first, and the decoder view second. Explicit dataset identity is required for a new store. Different decode options can coexist, e.g. selected MMB LOD. Schema version is 1; no migrations yet. SQLite and zlib are standard Python libraries. No graph execution.

Scope: selected resource database, not a persistent full million-entry TOC cache or all-resource import. No native visual conversion directly from SQLite yet, no schema-driven UI browser inside Blender, and no automatic reconstruction of missing textures. Blender source-record import passed at v0.49; see [native report](../research/local_validation_v049.md). Later revisions have not received a comprehensive native gate.

LOCpack source records retain CSV GUIDs and original field strings; no costume linkage is inferred. See [part 68 evidence](../research/localization_part68.md).
