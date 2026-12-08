# Contextual BV2 vector records

Targeted 32 complete original character/gear/animation graph documents selected by path fragments rayman_11, rayman_01, murphy_01, blendshape_driver, skeleton_bone_selector and extensions mgraphobject, mcompoundnode, manimsys. All 32 decode with existing reader. A broad unfiltered scan was stopped at the time limit; this is a targeted audit, not a whole-corpus census.

Explicit native:Constant nodes declare valueType. Counts:
- float2, tag 72, two IEEE float words: 33.
- float3, tag 56, three IEEE float words: 266.
- float3, tag 64, three compact integer-valued words: 6; observed (1,1,1), (90,0,0), (50,0,0), (16294,0,0).
- float4, tag 40, four IEEE float words: 25.
- quaternion, tag 40, four IEEE float words: 2.
- quaternion, tag 48, compact (0,0,0,1): 4.

Full IEEE records preserve all component bits. Compact values verified only for nonnegative integers; high-bit words remain unsupported in this typed view. No claim about compact float2/float4 or signed encoding. Tag 48 is also used by graph connections, so global reinterpretation would break graph semantics. Use explicit value declarations, preserve every original tagged word, and annotate contextual vector constants in database documents. Existing native constant conversion now accepts these observed forms, including compact float3 previously rejected by the consumer. Unknown contexts and other tags remain opaque.

All 336 typed annotations on the selected documents succeeded. Six BV2 tests and four native material tests passed locally on earlier fixture checkout with identical BV2 and native binding baseline modules; updated core/test blob hashes verified against commit. Database integration static only. No procedural graph execution, blink fix, complete BV2 type system or BVM dialect implementation. No game asset bytes committed.
