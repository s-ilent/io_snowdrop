# Barbara prize dance: direct source validation

Follow-up to [FBX bake parity](barbara_fbx_scale_bake_parity.md). The user supplied missing parts 60 and 75. Part SHA256: 60=230040cac3153ee4ec202d32fc9b01db623a7bc2931e4440bda937244efad4b8; 75=70e193f7825453941ccc1fe0fa5178fdf47dd35f628fff332b0dd2242c71b207. Original TOC validates all 2088 and 2325 chunk extents respectively; 1587 additional complete ANIM resources.

## Exact source resources

All three target files extracted directly using bounded WEST codec-19 extraction. Standalone transcription of current observed raw and ACL5 readers, not execution of the installed addon. Decoded every sample; finite and normalized quaternions, ACL hash and segment bit totals checked for compressed clips.

| File | Codec | Bones | Frames @60 Hz | SHA256 |
|---|---|---:|---:|---|
| chr_barbara_01_rig_realtime.anim | (0,0,0) | 298 | 2 | f0e1c91d80688ec2adb2de0a957b29cd50bdcdcbf4a233560df7b1ad739ba9de |
| chr_barbara_p_lvl_nrm_prize_dance_01.anim | (2,5,2) | 297 | 359 | eb8756be64ed401003d7e8d3361655b2ff1f8f10f89bba3363e9bd7f46d8f5db |
| chr_barbara_p_lvl_nrm_prize_dance_intro_01.anim | (2,5,2) | 297 | 119 | 1c302ba3743e5b4e0b824f3267169d4f19707a0dfa718c3ddc8ab03d42d7d253 |

The two reference samples are identical. Extra bone def_vfx_0; 297 common reference/motion names, same parents and exact packed TYPE values (129 mode 1, 168 mode 2). Reference local matrices match the costume-shop MMB locals with max component discrepancy 1.080813e-6. The real reference confirms the earlier cinematic candidate metadata. Prize dance scale components range 0.10000000149 to 2.00567531; intro 0.10000000149 to 1.89008789. Retain authored values.

## Independent export comparison

Repeat previous numerical experiment with original decoded samples replacing recovered FBX locals. At 72 exact common 12 Hz timestamps, mean local translation discrepancy against our 24 FPS FBX 0.04536 mm; mean maximum linear-matrix component discrepancy 0.0006077. Source FULL global joints versus our FBX mean 0.48141 mm. All common samples are exact integer source samples; even so FBX export interpolation/baking may contribute differences.

Against independent FBX, identical reference geometry/weights/binds, 43,398 weighted vertices over 13 meshes, 72 common samples:

| Candidate | Mean joint error mm | Mean vertex error mm |
|---|---:|---:|
| FULL | 38.2265 | 40.0412 |
| Compensation exact (before bake) | 14.3319 | 13.7439 |
| Compensation + simulated lossy TRS bake | 0.7592 | 0.7425 |
| Compensation with unscaled pivots + bake | 4.2791 | 2.7623 |
| Mode 1 FULL, mode 2 compensation + bake | 1.0467 | 1.8071 |
| Mode 1 compensation, mode 2 FULL + bake | 38.2433 | 36.9598 |

Expanded the two principal candidates to all 359 integer source samples against the independent 60 FPS FBX (15,579,882 weighted vertex-time samples per candidate; no morphs). FULL mean joint 38.6933 mm, mean vertex 40.5280 mm; compensation + bake mean joint 0.7702 mm, mean vertex 0.7525 mm, 98.14% reduction. Worst vertex discrepancy FULL 1100.82 mm, compensated+bake 35.86 mm. Units are the comparison's metre-scale source convention. This is not exact parity or native evaluation. Do not use the interpolated 24 FPS export as an all-359-sample decoder oracle.

## Expanded corpus

All available parts 15/16/60/61/62/75: 4335 complete of 5486 ANIM entries, 4329 modern envelope structures parsed (929136 bone records; 4319 ACL5, 7 raw, 3 ACL10); six rejections are deprecated ANIM12/13 with codecs outside the modern reader (five 13 (1,2,1), one 12 (1,0,1)). No claim of sample decoding across the full corpus. 4121 nonzero-only clips, 208 zero-only, no mixed; 300 ordered name/parent signatures, zero low-nibble variation, same three conflicting nonzero groups as earlier. 494 Barbara-named parsed clips, 466 reference-compatible by names and parent identities including the reference itself: 443 exact packed matches, 23 all-zero upper nibble with matching lower nibble, no other discrepancies; 28 other skeletons. This supports reference precedence, not a meaning for zero or actual game mode arithmetic.

## Acceptance

Direct source confirms the previous conclusion: use the existing explicit compensated-scale comparison mode for this motion. No evidence warrants universal compensation, changing FULL default, changing handedness, or adding lossy bake approximation to Blender. Native gate is now runnable with original clip and model files using tests/blender_action_gate.py -- --compensate-scale clip.anim shop.mmb [shop_hair.mmb]; the script tests native evaluated vertices against analytical compensation at selected integer source samples. Original engine modes 0/1/2 remain unresolved; the independent exporter compensates both nonzero groups for this motion, which is not proof of runtime semantics. No production changes or game assets committed. Audit scripts and metrics packaged separately.
