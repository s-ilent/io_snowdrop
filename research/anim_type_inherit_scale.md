# ANIM TYPE packed fields and reference-skeleton precedence

Follow-up to anim_type_scale_audit.md and legacy_animation_symbols_and_retargeting.md. Recovered original Kingdom Battle NSO; SHA256 0c29e715a91007b5d75cffb63951d2eedb317241a0b3d012b800359400e373b9, all three decompressed segment hashes verified. Static inspection with LLVM AArch64 disassembly. Addresses are image VAs for this exact binary.

## Direct evidence

The ANIM reader at 0xcbb2ec uses an embedded animation-data structure: bone count +0x00, channel objects +0x08/+0x10/+0x18, PRNT +0x20, TYPE +0x30. The containing resource used by animation-system setup has this structure at +0x18: bone count +0x18, parents +0x38, TYPE +0x48. This correspondence is independently supported by calls to the same frame-zero TRS accessor 0xcc416c with resource+0x18 (0xd421c8–0xd421d0; 0xd67e48/0xd67e74), whose three virtual calls read those embedded channel object offsets.

At 0xd64314 the first skeleton resource is used to build the 0x28-byte named skeletal records (see legacy_animation_symbols_and_retargeting.md). Newly allocated records default to Type=4, InheritScale=0, LOD=1, Parent/MirrorBone=0xffff, IsMirrorTranslate=0 (0xd643a0–0xd643d8). At 0xd6488c–0xd648ac the parent word and TYPE byte are copied: low nibble to +0x10 (Type), high nibble to +0x14 (InheritScale). This is a direct named-field mapping, not correlation with scale tracks.

A second path in 0xd4208c iterates reference resources. For the first loaded resource it calls 0xd6752c -> 0xd64314 (0xd42218, 0xd6775c). For subsequent resources, it looks up each bone name in the existing skeleton at 0xd42148; existing names bypass the insertion code (0xd42150/0xd42200). Only missing bones are added: same TYPE low nibble at 0xd421b4, high nibble at 0xd421dc passed as argument w6 to 0xd68054 (0xd421f8). That function writes the passed values into the same skeletal record (0xd6823c–0xd68250). Reference pose storage is separately populated for each resource at 0xd42230. Thus first loaded skeleton metadata takes precedence for shared names in this construction path; do not infer that each motion clip dynamically changes the rig's inheritance from its own TYPE bytes.

The precise runtime arithmetic of InheritScale 0/1/2 is not yet established. The reference-pose builder at 0xd67d9c samples frame zero and computes another set of transforms with parent rotation/translation composition and unit scale for nonroots; it has not been established as the general playback inheritance evaluator. Do not use this reference-processing function to assign enum meanings.

## Modern ANIM corpus cross-check

Re-extracted all 2748 available ANIM files from the original TOC and parts 15/16/61/62 with the same bounded reader as anim_type_scale_audit.md, grouping by exact ordered bone names and parents. All 178 clips with any zero high nibble have zero for every bone; 2570 have nonzero high nibbles for every bone. No mixed clips. 273 distinct skeleton signatures: 18 zero-only, 24 with both all-zero and all-nonzero clips, 231 nonzero-only. Among the 255 signatures with nonzero clips, 252 have exactly one nonzero vector and three have conflicting nonzero vectors:

- Mexican skeleton: 93 bones, 51 clips, 27 vs 24; def_guitar_0 and def_trumpet_0 differ 1 vs 2.
- Toad: 274 bones, 10 clips, 9 vs 1; def_sword_0 differs 2 vs 1.
- Eye bumper: 10 bones, two clips, noarm_hand1 vs rig_realtime; eight squash controls differ 2 vs 1.

Selected real character evidence:

| Resource/group | Bones | High nibble 0 | High nibble 1 | High nibble 2 |
|---|---:|---:|---:|---:|
| chr_rayman_01_rig_realtime.anim | 250 | 0 | 127 | 123 |
| chr_murphy_01_rig_realtime.anim | 188 | 0 | 102 | 86 |
| cin0058_sq010_sh010_chr_barbara_realtime.anim | 297 | 0 | 129 | 168 |
| chr_rayman_p_lvl_nrm_loco_crouch_01.anim | 250 | 250 | 0 | 0 |
| chr_murphy_cmp_lvl_nrm_interaction_slingshot_01.anim | 188 | 188 | 0 | 0 |
| cin230_sq010_sh030_barbara_anim_air_yeah_03.anim | 297 | 297 | 0 | 0 |

Exact Barbara 297-bone group: 33 character-named clips, 26 identical nonzero vectors, seven all-zero. Rayman main 250-bone group containing its reference: 64 clips, 61 identical nonzero vectors, three all-zero. Murfey 190-bone wrapper group: 62 clips, 53 identical nonzero vectors, nine all-zero. Barbara's actual chr_barbara_01_rig_realtime.anim is indexed in missing archive part 60; the cinematic is a corroborating candidate, not the authoritative reference.

## Implementation decision

The legacy executable identifies the bitfields, and the modern distributions are consistent with that mapping. This does not prove modern runtime enum arithmetic or that all-zero vectors mean unspecified rather than a real mode. Do not treat zero as an explicit override, and do not infer per-bone values from majority voting when the reference is unavailable. Resolve the actual SkeletonData.SkeletonAssets resource, verify names/parent identities, preserve original bytes and explicit unresolved states, then establish the evaluator for 0/1/2. Keep FULL and compensated comparison modes until that math is known. No production behavior changed. No binaries/assets committed; native Blender not executed.
