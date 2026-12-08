# Murfey full-model animation validation

Follow-up to murphy_animation_wrappers_and_classic_eyes.md. Actual supplied chr_murphy_01.zip contains chr_murphy_01/rig/chr_murphy_01_rig_realtime.mmb, 2,811,132 bytes, SHA256 b0f6e66d5a63e89b49413ad607af59474c4cdc2988c0a3af341ac97a56ebcec2. First 106,116 bytes exactly equal the original TOC part-62 chunk decoded from the supplied archive. Full geometry no longer blocked on part 236.

Tested v0.50.7 commit 2ce1b0af5892686b0cd796826f40a60da05ee1c3 core modules reconstructed from the earlier fixture checkout and subsequent patches; Git blob hashes verified against main: MMB ac252670e5451e603777837931fe3d89a5df9925, GPU records 9424235fc34da4f587aedbf2f4b2bb560f689a74, ACL e835374b64dc6000007dc2c7747178af76f3de93, ANIM 24dac160ce0470e0ba0aa014f438fec55fe7aa13, ActionPlan 2d13d9c0b1430190cf3dcb07866eff7d81ac04b0, coordinates 5d47ed037af66161b26eed904c5a0ab80b28f911, affine rig 66e67e15bf6a146d8258e6fcbb4eb0c04dace5fd, rig bb8836eb921b5c969f124caee55c76d333117de8, mesh encoding 710bcfb392a52608eeb89656e96ae716ae078f01, layout b6c7a8d1fd57a9b3fd89889a1f1ab179522a1d81, meshlets 0bab46aa9c1d35f5711901f15a5ad21013841b83. Used fixture archive extractor with libzstd for original clip payloads, not a current full checkout.

## Geometry

188 source bones, 348 affine rig plan nodes, seven logical LOD0 mesh sections, no inline morph deltas.

| Section | Vertices | Triangles |
|---|---:|---:|
| msh_clothes | 3987 | 6892 |
| msh_jewel | 330 | 608 |
| msh_body | 14024 | 26078 |
| msh_eyes | 1540 | 2944 |
| msh_eyebrows | 110 | 160 |
| msh_wings | 282 | 480 |
| msh_teeth | 9215 | 16532 |
| Total | 29488 | 53694 |

34 physical records. Decoded physical levels 0–4 (existing physical mode clamps shorter sections); totals (vertices, triangles): (29488,53694), (15368,26847), (8366,13422), (1296,1342), (595,435). No parser changes needed.

## Animation

75 TOC entries with basename prefix chr_murphy and extension .anim. 69 complete from supplied archives, six unavailable. 62 identity-wrapper bindings and five direct/subset bindings accepted. Each of the 67 was tested at first/middle/last integer samples (201 poses). Reference: evaluate original ACL locals in original clip hierarchy, including wrapper nodes; use model default locals for unmatched target controls. Comparison: use ActionPlan.sample with corrected axes, reconstruct source-coordinate basis from its emitted Blender TRS channels, evaluate actual affine helper chains, and compare vertex deformation from the helper skin matrices against independently accumulated source global * original palette inverse bind skinning, with source weights. Worst source-global matrix component residual 2.714624697253143e-08; worst skinned vertex component residual 9.170185860662983e-10. No sample exceeded 1e-5. Worst cases occurred in the 176-bone appear/disappear subset clips, not the wrapper clips.

Rejected: chr_murphy_01_rig_realtime.anim (unsupported outer channel codecs); chr_murphy_sandwich_re-export_pr_cin_igscake.anim (separate cake prop skeleton). These are not ordinary supported character-motion failures.

Limitations: sampled numerical validation, not all-frame Action bake, native Blender/FBX playback, topology reconstruction, material/texture validation, or original game runtime parity. No Blender executable here. No Hunter execution. No production change or new infrastructure needed. Local full-model numerical results support the previous wrapper omission fix. Native acceptance should import the supplied MMB as Source pose, then play representative wrapper and subset clips.
