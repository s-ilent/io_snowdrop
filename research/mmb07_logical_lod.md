# MMB-07: logical LOD mapping

The packed word is eight low-to-high nibbles. All 186 headers in the 36 complete models (versions 22–24) use these six patterns:

| Map | Physical count | Sections | Logical 0–7 |
|---|---:|---:|---|
| f0000000 | 1 | 22 | 0 0 0 0 0 0 0 unmapped |
| 11111110 | 2 | 1 | 0 1 1 1 1 1 1 1 |
| 22222210 | 3 | 7 | 0 1 2 2 2 2 2 2 |
| 33333210 | 4 | 101 | 0 1 2 3 3 3 3 3 |
| f3333210 | 4 | 2 | 0 1 2 3 3 3 3 unmapped |
| 44443210 | 5 | 53 | 0 1 2 3 4 4 4 4 |

Every nibble either references an existing record or equals 15; every physical record is referenced. Nibble 15 only occurs at logical 7, in all sections of five costume-shop models (22 sections), Teensie 03 msh_weaponBall_03 and Teensie 04 msh_scalp_04. The importer treats 15 as unmapped, never inventing a fallback. Runtime visibility versus whole-level exclusion is not established. Prior Kingdom Battle deserializer research also identifies an eight-nibble mapping and fallback generation but did not trace the runtime selection consumer. That older research does not prove modern runtime behavior.

The decoder supports explicit logical selection via lod_mode='logical' and an optional selection list that records mesh names, physical record indices or None, and packed maps. It continues to default to physical mode for programmatic backward compatibility. Blender import defaults to logical mode with a physical option; the collection records source_lod_mode, source_requested_lod and source_lod_selection JSON per file. The importer rejects an entirely unmapped selection before scene mutation. Individual objects retain source_lod as the physical index. Malformed maps with non-existent physical indices other than 15 are rejected.

Full corpus audit with SHA-256 verified inputs against v0.26: 288 logical model-level selections, 1464 mapped section selections, 24 unmapped section selections. Each decoded mesh compared field-for-field to its selected physical record. Seven model-level selections differ from clamping (all at logical 7); five are entirely unmapped. All 141 previously decoded physical model-LOD combinations remain field-for-field identical to v0.26. 71/71 local standalone tests pass, six new tests for nibble order, actual selection different from clamping, unmapped records, mixed maps, malformed maps, and invalid modes/ranges. Syntax compilation passes.

Distance thresholds, precise runtime sentinel policy, and simultaneous import of every LOD remain open under MMB-07b. Observed post-LOD float tuples are usually one value and vary by mesh, not by physical LOD count; no threshold interpretation claimed. Native Blender execution of this revision remains outstanding. No CI, game data or unrelated changes.
