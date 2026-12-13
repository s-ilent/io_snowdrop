# ANIM TYPE metadata and scale inheritance

Follow-up to [scale inheritance](animation_scale_inheritance.md) and [edit-bone roll](barbara_edit_bone_roll.md). Question: is the outer ANIM TYPE byte a stable per-bone source scale-inheritance flag? No additional comparison export or game runtime available.

Using original WEST TOC and parts 15, 16, 61, 62, a standalone structural reader following the committed archive and ANIM layouts enumerated 5,486 ANIM entries. 2,748 have every chunk available in these four parts; all 2,748 yielded the complete TYPE/PRNT/NAME and channel-selector arrays (494,711 bone records), including raw and newer ACL envelopes. This is metadata extraction, not sample decoding. No extraction/parser errors in this subset.

| TYPE (hex) | Records | Absent scale selector | Constant scale selector | Animated scale selector |
|---|---:|---:|---:|---:|
| 04 | 18,662 | 7,556 | 1,884 | 9,222 |
| 14 | 183,113 | 85,339 | 20,100 | 77,674 |
| 24 | 292,397 | 114,925 | 49,186 | 128,286 |
| 05 | 220 | 220 | 0 | 0 |
| 15 | 317 | 300 | 8 | 9 |
| 17 | 2 | 2 | 0 | 0 |

Clip-level distinct TYPE sets: {14,24}: 2459; {04}: 124; {14,15,24}: 93; {04,05}: 54; {14,15}: 9; {14}: 6; {24}: 2; {14,15,17,24}: 1. The three common values appear with all three scale selector states. The byte does not directly encode whether the clip contains a scale track.

Grouping by exact ordered bone names AND parent indices produced 273 skeleton signatures; 27 have more than one TYPE vector across clips. Masking with 0x0f leaves zero signatures with varying vectors. For example:
- Barbara: cin0058_sq010_sh010_chr_barbara_realtime.anim vs cin230_sq010_sh030_barbara_anim_air_yeah_03.anim: all 297 TYPE bytes differ; the first has 14/24, the latter 04 on every bone.
- Murfey: chr_murphy_01_rig_realtime.anim vs chr_murphy_cmp_lvl_nrm_interaction_slingshot_01.anim: all 188 bytes differ; latter all 04.
- Rayman: chr_rayman_01_rig_realtime.anim vs chr_rayman_p_lvl_nrm_loco_crouch_01.anim: all 250 bytes differ; latter all 04.
- Murfey wrapper clips also change 15 to 05 on the two wrapper nodes.

MMB24 embedded bone records contain name, local matrix, parent and file-local auxiliary index; no separately decoded inheritance flag. The stable low nibble in ANIM is evidence of a possible structural classification; it is not evidence for compensation. The common low nibble 04 spans the deform hierarchy in both Barbara and Rayman, which have different rest-pose sensitivity to compensation. The high nibble varies with clip, often entirely zero. Neither can currently justify a fixed rig-wide or per-bone inheritance rule. A clip-dependent rule remains possible; do not conflate these findings with proof against it.

Keep source TYPE bytes unchanged, retain explicit FULL and compensated comparison modes, and do not alter the default based on this metadata. Next discriminating evidence: matching source clip and compensated export, or original animation/retarget graph semantics that directly identify the scale space. Native Blender evaluation is still pending. No production changes or proprietary asset bytes committed.
