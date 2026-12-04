# MMB-02: GPU rigid skinning

The same implicit unit-weight convention established by MMB-01 occurs in the GPU secondary deformation source stream. Semantic 3 format 15 is present without semantic 2. Source strides are 20 bytes without morphs, 28 bytes with one half4 morph. Primary UV data, secondary UV correspondence, source descriptor stride and payload span checks remain unchanged. Do not infer the skinning convention from the GPU output stream.

Three affected sections, four physical LODs each:

| Model | Section | Source stride | Vertices across LODs | Triangles across LODs | Palette | Inline morph |
|---|---|---:|---:|---:|---|---|
| Rabbid 01 | msh_teeth | 28 | 260 | 334 | def_R_tooth_0, def_L_tooth_0 | bs_teeth_bwah |
| Teensie 02 | msh_wateringCan_02 | 20 | 1012 | 1331 | def_wateringCanMain_0 | none |
| Teensie 04 | msh_scalp_04 | 20 | 6388 | 12290 | def_headBack_1 | none |

All 7660 index records have (k,0,0,0), k within the mesh palette. Rabbid teeth use each palette index 130 times; all 13955 triangles are single-bone. Existing unit-weight decoding now applies to both paths. Nonzero unused indices and out-of-range palette indices rejected. Morph attribute and W checks remain strict.

Full model LOD0 results:

| Model | Meshes | Vertices | Triangles | Morph channels |
|---|---:|---:|---:|---:|
| Rabbid 01 | 3 | 5730 | 9896 | 26 |
| Teensie 02 | 10 | 52383 | 84923 | 23 |
| Teensie 04 | 6 | 23415 | 41960 | 22 |

All three decode every physical LOD and produce rest frames. Full 36-model corpus rerun with SHA-256 matched inputs: 33 decode; 32 decode and produce rest frames; Ride has unchanged RIG-04 bind conflict. 116 previously decoded model-LOD combinations, including Ride, compared field-for-field with v0.21 and are identical. Remaining parser failures: Teensie 03 alternative LOD header, Spikyhand MMB22, Squirrel MMB23.

49/49 local standalone tests pass, including five new GPU rigid fixtures for morphs, invalid palette index, nonzero unused indices, invalid morph W, and truncation. No native Blender execution or CI in this revision. The existing importer consumes unit weights and morphs without adapter changes. No game binaries committed.
