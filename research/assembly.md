# Character assembly — v0.17

The realtime Rayman 01 body and hair both contain msh_helico and msh_hair_helico. Each pair matches exactly in positions, triangle ordering, normals, tangents, UVs, colors, weights, palette matrices and morph data. File offsets differ. Suppress duplicates only when section names, physical LOD and resolved material mappings also agree; preserve all source paths. This is not a vertex weld. The option can be disabled. An explicitly empty material override now disables filename heuristics.

Actual LOD0 checks, using supplied archives privately:

| Model pair | Source sections | Assembled sections | Vertices | Triangles | Morph channels |
|---|---:|---:|---:|---:|---:|
| Rayman realtime | 12 | 10 | 35949 | 58305 | 42 |
| Rayman worldmap | 12 | 10 | 35949 | 58305 | 0 |
| Rayman costume shop | 12 | 12 | 37432 | 60127 | 42 |

Costume-shop sections differ, so are retained. No degenerate triangles in the realtime body/hair LOD0. Source vertex-normal vs geometric-normal dot products overwhelmingly positive (only 88 negative out of 60127 source triangles before deduplication, using a 1e-9 threshold); keep winding unchanged. Source Y spans approximately 0 to 1.464.

Several left/right morph pairs are mirrored as expected, supporting XYZ delta interpretation. CORR_brows_midcorrugatorFull has ten vertex displacements greater than 0.2 source units, maximum 0.918569; its head is only ~0.241 units wide. The five pairs have matching magnitudes (likely seam duplicates). Preserve data unchanged; driver semantics and visual correctness unresolved. Do not treat corrective keys as validated expressions.

Local standalone tests: 22/22, including seven new assembly checks. No native Blender run of this revision. Automatic CI removed at user request; local Blender scripts retained. Actual texture payload archive 370 still missing.
