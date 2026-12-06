# Rayman clothing seam audit

User reports visible seams in Unity and Sophia; supplied two clothing screenshots. Exact downstream asset/FBX importer settings and shader inputs are not available. This audit measures source topology and tangent frames; it does not reproduce either renderer.

## Actual source samples

Used the supplied rayman-local-validation-samples.zip (standard Rayman body/hair) and chr_rayman_11.zip (Classic main/shop). Logical LOD0, decoded by the experimental checkout parser blobs mmb24.py a8d500d090d335fad4673219a6f14f760e39bfc7, gpu_records.py 0083cfa7433161bf3d43b1e9760c1a6091c0748a, mesh_encoding.py 710bcfb392a52608eeb89656e96ae716ae078f01. Current parser adds the wide Bubble Dreamer GPU adjacency variant; the clothing records are the original narrow layout.

Group vertices by exactly equal decoded XYZ within a section. For each group with differing UV0, compare its first vertex with each remaining vertex; report pairs (not unique edges). Independently accumulate area-weighted geometric normals using indexed incident triangles only, not the source normals. This is an illustrative normal-recalculation experiment, not a claim about the exact Unity or Blender normal generator.

| Metric | Standard msh_clothes | Classic msh_clothes_11 |
|---|---:|---:|
| Source vertices | 10964 | 6937 |
| Distinct positions | 9920 | 5902 |
| Triangles | 19740 | 11744 |
| UV-split groups | 1010 | 991 |
| Compared pairs | 1041 | 1035 |
| Identical source normals | 1041 | 1035 |
| Identical skin weights | 1041 | 1035 |
| Identical morph deltas | 1041 | 1035 |
| Identical tangent float4 | 25 | 2 |
| Tangent direction difference >5 degrees | 876 | 977 |
| Opposite tangent sign | 0 | 222 |
| Identical GPU adjacency triangle sets | 1041 | 1035 |
| Recalculated normal difference >5 degrees | 955 | 986 |
| Index boundary edges | 2136 | 2064 |
| Boundary edges with one exact-position counterpart | 2064 | 2032 |

For direct pairs differing in UV0 (excluding same-UV members in the groups above), illustrative independent normal angle median/p95/max: standard 30.53/99.08/108.94 degrees; Classic 30.61/82.49/94.39 degrees. Stored normals are all nonzero, lengths 0.99378–1.00584 and 0.99378–1.00569 respectively. Stored tangent lengths 0.99403–1.00603 for both. Max absolute dot of normalized stored N and T 0.01140 and 0.01105, consistent with quantization. Approximate normalized UV triangle tangent average projected onto stored normal (not MikkTSpace) differs from stored tangent by median/p95 0.26/1.49 degrees and 0.34/1.75 degrees over vertices with usable derivatives. Strong evidence for correct tangent component decoding, not proof of exact engine tangent-space shading. All clothing UV-split vertices have GPU adjacency references across the source index splits. The adjacency points to the same spatial neighborhoods even though UV tangents differ.

Do not average tangents across UV islands or assume every coincident position is weldable. For example, standard non-GPU msh_hair has 397 of 404 UV-split comparisons with normals differing by >5 degrees, and ten pairs with differing weights. Those are not equivalent to smooth clothing splits.

## Presentation and export implications

Current Blender import preserves original source vertex indices, flips winding on reflection, sets custom normals from source vertices, stores corrected source tangents/sign as generic POINT attributes. Normal Map nodes use Blender's generated tangent frame, not these custom attributes. The FBX/Unity path must be checked for actual normals and tangents delivered to the destination, not just existence of the attributes on the Blender mesh. In particular, if normals are recalculated on split vertex topology, large seams can appear. Native packed normal decoding is AG (alpha X, green Y); direct packed texture use as a conventional RGB normal map is not equivalent. The legacy preview leaves packed_normal unconnected; native_normal explicitly decodes AG and negates Y for Blender UV V inversion. Do not double-apply the conversion in another renderer. Check the actual destination shader/texture pipeline.

## Possible Blender presentation topology reconstruction

Separate from source decoder. Group by exact position, normal, weights, every morph delta and point-domain color; retain UV and tangent data per original corner. A numerical trial of this conservative key on the two clothing meshes gave 9920 and 5942 output vertices, zero collapsed triangles, zero duplicate unoriented faces, zero edges with >2 incident faces. Standard boundary edges reduced to 72; Classic to 112 (not 32, because other point attributes prevent some exact-position merges). This trial is not a full manifold/connected-component or animation/export validation; a production weld should use matching boundary edge neighborhoods and preserve per-corner data rather than welding all coincident positions globally.

First diagnose downstream normals versus normal-map/tangent basis: inspect delivered normals with normal mapping disabled, then compare import vs calculated normals, then test with correctly decoded normal maps and appropriate imported tangent data. No production change in this pass; no Blender/Unity/Sophia runtime available here. Preserve source split topology and raw snapshots.
