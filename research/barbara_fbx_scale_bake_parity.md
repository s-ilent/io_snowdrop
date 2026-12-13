# Barbara prize-dance: separating inheritance from FBX baking

Follow-up to animation_scale_inheritance.md, anim_type_inherit_scale.md and scale_inheritance_reference_constraints.md. Actual supplied independent FBX SHA256 a9e93d32d4b17a708950dca878065b0709cdaa3793893d6b9609f8a2b613c8e7, our FBX 30f2090d73cf420f4d456b3976247a5cc7e1cc826c94ba4fdcde225fa92c87ca, original Barbara archive 8f452b6c5881ab597b8b88d6d5781eb4b623a89c76c42cc82b95626873827611. Both name chr_barbara_p_lvl_nrm_prize_dance_01, which the original TOC locates in missing part 75; authoritative reference chr_barbara_01_rig_realtime.anim in missing part 60. No original samples of this motion available. Both exports were Blender 4.5.17 LTS FBX7400 (24 and 60 FPS). Compare 72 common timestamps at 12 Hz using recorded curves; not 72 identical frame numbers.

## Recover controls independently of deform helpers

Read the actual standard and costume-shop MMB skeleton matrices and the FBX BindPose records (not the currently posed Lcl properties). All 297 shop bones have common names and identical composed reference transforms in the standard model within 4.11e-15. Match parent identities. Fit orthogonal spatial basis, uniform unit scale and translation to all bind pivots in each FBX. Max pivot residual in source units 1.91e-7 (our export), 2.94e-6 (comparison export). Fit each constant bone-axis basis from its bind orientation (polar decomposition of source global linear frame, FBX bind basis in common axes). Include FBX bone/unit scale separately from position scale: comparison FBX has positions scaled by approximately 100 in bone coordinates, so the fitted global linear conversion for pivots is 10000 rather than 100. Ignoring this produces a spurious factor-100 difference in stretch.

Recover source-control globals from our evaluated FBX hierarchy by undoing these fixed bases; recover local matrices via parent inverse. All 297 controls available, including unweighted ones. Original data from cin0058_sq010_sh010_chr_barbara_realtime.anim yields 129 mode-1 and 168 mode-2 bytes with exactly matching hierarchy; not the authoritative reference. Compute predicted global poses from the same recovered locals. This tests transform composition, not direct compressed decoder parity.

## FBX is not an exact observation of compensated pose

Compensation with full parent scale on the joint translation and rotation-only inheritance on its linear block yields orthogonal global columns. For a conventional FBX inheritance hierarchy, converting these globals to relative matrices can introduce shear (observed max normalized-column Gram deviation 0.36216). Exporting only TRS projects that shear away. Simulate this independently: transform desired globals into the comparison export bone bases, invert desired parent to obtain relative matrix, take column lengths as scales, convert normalized columns to quaternion directly with largest-component branch and normalize quaternion, recompose ordinary parent-times-local hierarchy. This is a numerical bake approximation; no Blender runtime or actual exporter invoked. Also tried polar rotation projection, which gives larger error.

| Candidate | Mean joint error (mm) | 95th-percentile joint error (mm) | Mean vertex error (mm) |
|---|---:|---:|---:|
| FULL | 38.1684 | 124.0955 | 39.9840 |
| Compensated, exact before bake | 14.3412 | 54.2844 | 13.7402 |
| Compensated + direct-quaternion TRS bake | 0.7829 | 2.6052 | 0.7067 |
| Compensated but unscaled pivots + bake | 4.3124 | 14.9013 | 2.7782 |
| Mode1 FULL, mode2 compensated + bake | 1.0738 | 4.0899 | 1.7783 |
| Mode1 compensated, mode2 FULL + bake | 38.1838 | 125.2731 | 36.9010 |

Mean error measured in our metre-scale source coordinate convention; not a measurement in the original game. Polar TRS projection instead of direct quaternion gives 2.2076 mm mean joint error. Under best model, direct local translation mean discrepancy 0.0512 mm and mean maximum local scale-component discrepancy 0.000587 excluding the unweighted def_upHair_0 leaf. That leaf has authored MMB scale 0.09999993 and our FBX recovered local scale ~0.1; comparison uses approximately unit effective scale. It has no child or skin weight; retain source value. Excluding it, mean principal-stretch discrepancy 0.001493. Remaining joint error mainly hair chains (largest per-bone mean 4.59 mm), possible bake/interpolation and source differences.

## Same-geometry skinning control experiment

Use the comparison FBX's identical 43,398 vertices, actual mesh bind transforms, skin inverse links and weights for both ground truth and every prediction; no nearest-neighbor mesh matching or geometry reconstruction in this test. Every weighted bone mapped. Evaluate all 13 meshes at 72 timestamps (3,124,656 vertex-time samples); linear blend, normalize nonzero weights. No morphs included. Full vs compensated + simulated bake per-mesh mean error / p95 (mm): body 46.778/169.680 vs 0.801/2.815; head 37.525/105.453 vs 0.702/2.048; hat 64.755/194.943 vs 1.147/3.144; feather 92.333/277.935 vs 1.526/4.663; axe blade 98.727/244.296 vs 0.939/2.789. Mean weighted vertex error reduced 98.23%.

## Implications

Independent export strongly supports the existing explicit compensated-scale comparison mode for this particular Barbara clip. The remaining discrepancy before FBX baking is not evidence of different game scale arithmetic. The comparison exporter appears to compensate both flag groups for this example; its behaviour cannot identify Snowdrop modes 1 and 2. Do not replace FULL universally (modern reference-pose tests contradict that), do not reproduce lossy FBX bake in Blender's source-pose evaluator, and do not normalize authored leaf scales or flip handedness to match the independent export. The exact native Blender compensated-mode gate for this motion requires part 75 or a fresh user export from that mode. A direct pre-FBX Blender vertex/matrix dump is a better test than FBX.

Re-extracted legacy Kingdom Battle NSO and verified SHA256 and all segment hashes; confirmed nibble split at 0xd64890–0xd648ac and second path at 0xd421d4–0xd421f8. Reviewed animation-region direct field-access/stride and nibble extraction candidates, but no new playback equation or enum value mapping verified. Current evidence supports an explicit comparison option rather than automatic inference. No production behaviour changed, native Blender/game execution or proprietary bytes committed. Offline experiment scripts and outputs packaged separately.
