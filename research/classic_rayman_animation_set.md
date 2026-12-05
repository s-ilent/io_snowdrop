# Classic Rayman animation-set audit

Question: does Classic Rayman (Rayman 11) have dedicated animations, or use the shared Rayman animator?

## Catalogue and source evidence

The supplied WEST TOC indexes 5,486 .anim, 2,541 .serveranim, 320 .manimsys and 68 .manimsubsys resources. No path among these identifies a Rayman 11 / Classic Rayman-specific animation set (case-insensitive search for rayman followed within eight characters by 11, classic, original or 1995, or classic followed by rayman). There are 661 .anim paths containing rayman, including other-character clips, transformations and cinematics.

From the original supplied archives:

- Part 74: steambot/game system data/juice/costume/costume_rayman_rayman1.costume explicitly names Classic Rayman and selects steambot/graph objects/gear/skn_rayman_11.mgraphobject and skn_rayman_11_costumeshop.mgraphobject as main/shop gear.
- Part 16: both gear graphs decode as BV2. The main graph references chr_her_rayman_11_rig.mmb and skeleton_bone_selector_by_name.mcompoundnode, with native:GearInputs_Inside and native:GearOutputs strings. The shop graph references the main and shop MMBs. Neither references an animation clip, system, subsystem or mapping list.
- Part 16: steambot/graph objects/character/chr_rayman_01_uaf.mgraphobject references both chr_rayman_01_rig_realtime.mmb and steambot/animation/chr_rayman_01_uaf.manimsys, with native:GearInputs_Outside.
- Part 15: the standard UAF system has one SkeletonData.SkeletonAssets element, whose Filename is steambot/baked/snowdrop/animation/chr_rayman_01_rig_realtime.anim. Its retargetingSetup has one element with PerBoneRetargetTypes. This does not establish engine runtime retarget semantics. No dedicated Classic Rayman animation system was identified. The standard system's animation mapping list and associated mappings reside in unsupplied part 22; these are shared graph-to-clip mappings, not evidence of a Classic-specific animation set.

## Clip compatibility

Read the actual current available archive parts 0,14,15,16,40,61,62,68,71,74,235,318. Of 5,486 clips, 2,748 have all chunks available, 2,740 parse using existing ANIM reader, eight reject unsupported channel codecs, 2,738 unavailable. Compared parsed clip names/parents with the actual Classic Rayman main MMB skeleton (210 bones) from supplied chr_rayman_11.zip. None of 552 parsed Rayman-named clips satisfies strict binding. Two unrelated three-bone Lum clips technically satisfy subset binding; this is not evidence of useful Rayman animation.

The UAF BV2 graph contains 495 distinct .anim path candidates; 494 available and parsed, one unavailable. None binds strictly to Classic. 414 clips have 239 source bones, 37 extra source names, eight missing target names and zero shared-parent conflicts. 64 have 250 source bones, 48 extra source names, eight missing target names and zero shared-parent conflicts. Remaining 16 have various skeletons and zero shared-parent conflicts, but should not be assumed appropriate solely from names/parents.

The explicit reference skeleton ANIM in part 61 has 250 source bones. It shares 202 names with Classic's 210, 48 source-only names, eight target-only names, zero shared-parent conflicts. The running clip chr_rayman_p_lvl_nrm_loco_run_01.anim has the same counts. Eight Classic-specific names: rfx_L_eye, rfx_L_pupil, rfx_L_up_eye, rfx_L_dn_eye, rfx_R_eye, rfx_R_pupil, rfx_R_up_eye, rfx_R_dn_eye. Many source-only bones are eye/eyelid, hood, brow, hair, wing and accessory controls.

## Conclusion

Evidence strongly favors a shared Rayman animator driving gear-specific skeletons, not a dedicated Classic Rayman set. Exact runtime mapping and rest/pose conventions for the eight eye controls remain unverified. A future importer should permit explicit conservative shared-bone projection for appropriate costume rigs, preserve unmatched target defaults, reject changed parent identities, and validate animated skinning and eye behavior against the real model. Do not globally disable the current strict binder. No production code changed in this audit; no Blender execution or new archive request required for this conclusion.
