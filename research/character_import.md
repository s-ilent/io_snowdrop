# MMB24 character decoding — v0.15

The GPU-deformed character variant has two descriptor sets. The primary geometry file range has only the stream-1 vertex data (UVs and optional colors), preceded by 0 or 8 observed padding bytes, followed by u16 triangle indices and possible index tail padding. The 60-byte LOD record has nine primary u32 words followed by six secondary u32 words. Secondary words 1/2 and 4/5 specify absolute file offsets and lengths. The first secondary span has 16 bytes per vertex, with a duplicate first UV (verified on every decoded vertex); remaining fields are not decoded. The second secondary span contains per-vertex attributes described by descriptor set 2. Positions, weights, normals, tangents and semantic-9 half4 attributes reside here.

The post-LOD name table matches semantic-9 channels one-to-one. Direct XYZ delta interpretation is provisional; W=0 and finite values verified. Corrective drivers, source shader transforms and texture-backed morphs are not yet reconstructed.

Rayman 01 realtime body: 22,335 vertices / 38,908 triangles at LOD0, all base positions exactly matching the worldmap variant. Hair: 15,069 vertices / 21,219 triangles. Together: 250 bones, 200 unique palette indices, 36 shared indices with identical inverse binds. Exact inverted bind matrix times source inverse bind is identity within 4.1e-16 (double precision). Rigid rest frames retain pivot translations but approximate affine basis; no claim of exact game pose or animation parity.

Corpus: 22/36 complete models pass all physical LOD decoding and rigid rest-frame construction, 80 model-LOD combinations, 693,833 decoded vertices and 1,054,493 triangles. Fourteen fail explicitly on unsupported variants. Seven synthetic unit tests passed; older 108 standalone regressions also passed in the legacy bundle. Native Blender smoke test is supplied but not run.

No game binaries or extracted texture data are included.
