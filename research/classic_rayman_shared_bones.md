# Explicit reference-checked costume projection

Compare the original Classic Rayman MMB (210 bones) and standard Rayman body MMB (250). 202 shared names, no parent conflicts; 200 source local matrices exactly equal. def_facePanel_R_0 and def_facePanel_L_0 have identical translations but source uniform scale approximately 1.999999 versus Classic 0.999999; both are unweighted leaves in the Classic main model. Preserve these at target defaults alongside eight exclusive eye controls. The reference ANIM has quantized deviations (up to 0.002315 against source MMB), so use the original reference MMB for the strict local comparison instead.

New opt-in ActionPlan reference_bones checks exact source names/parents against the reference and target, rejects differing non-leaf locals, excludes differing leaf locals, and maps only supported shared tracks. Strict default unchanged. This is projected source-local motion, not a reconstruction of Snowdrop's retargeting evaluator.

Local real-asset numerical checks with the corrected axis convention:
- chr_rayman_p_lvl_nrm_loco_run_01.anim: 134 samples, 210 target controls, 200 animated, 10 defaults. At first/middle/last samples, max source-global matrix residual 1.965e-8, max vertex skin residual 1.814e-9.
- chr_rayman_p_hub_shop_acting_angry_a_01.anim: 37 samples, same mapped/defaulted controls; max source-global residual 1.704e-8, max vertex skin residual 1.551e-9.
- Both rejected in strict mode as before. 11 existing ActionPlan and ANIM container tests pass using local earlier checkout, whose ActionPlan baseline and ANIM, ACL, affine and coordinate modules match current main. Local MMB parser predates the wide Bubble Dreamer adjacency variant but successfully decodes this unchanged Classic MMB. Direct skinning comparator tests mathematical projection, not visual parity or runtime retargeting. No native Blender execution. UI integration static only.
