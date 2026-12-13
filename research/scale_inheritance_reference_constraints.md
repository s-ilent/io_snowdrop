# Scale inheritance: modern inverse-reference constraints

Follow-up to anim_type_inherit_scale.md. The legacy NSO establishes the two packed fields, but the general playback consumer and exact enum arithmetic are still unidentified. Reinspection of the reference-pose builder at 0xd67d9c (especially 0xd67f48–0xd6802c) and the insertion path at 0xd68468–0xd6857c shows parent translation/rotation composition and unit scale in the nonroot reference transform. Neither reads the named InheritScale field in those operations; neither is evidence for any of the enum's playback modes. The setup helpers 0xd65b54, 0xd65d9c, 0xd66624 build name/index lookup lists, not transform composition. No new runtime equation verified.

## Independent modern rest-pose comparison

Using available WEST parts 15/16/61/62 and the original TOC, 83 uniquely matched basename candidates for ANIM and first MMB chunk. 76 passed bounded MMB24 skeleton/auxiliary parsing, name and parent-identity projection, nonzero inheritance values 1/2, and nonempty auxiliary tables (5,862 model bone records, 2,040 mode 1, 3,822 mode 2; 1,018 auxiliary matrices). One missing-name pair, four non-MMB24/header rejections and two flags/auxiliary exclusions. Basename matching is an audit selection rule, not proof of the engine's actual reference resource choice.

Test embedded MMB local transforms, not the animation frame-zero pose. For each auxiliary inverse reference I_i, compare max absolute component of G_i * I_i - identity against 1e-4. These references are not universally exact even under full composition (see rig01_02_reference_transforms.md). Candidate math is analytical, not Blender/native engine playback. Five candidate operations, assigned independently to modes 1 and 2 (25 combinations): full affine parent*local; rotation-only parent linear with full parent translation (compensated); rotation-only parent for both; separate rotation and componentwise scale product with full parent translation (TRS); separate TRS with unscaled parent translation. Rotation-only chains use accumulated orthogonal local rotations, not re-orthogonalized sheared parent globals. The TRS decomposition uses SVD orthogonal factors and column magnitudes and is not a signed-scale/runtime implementation.

| Mode 1 candidate | Mode 2 candidate | Matrices under 1e-4 |
|---|---|---:|
| full | full | 974/1018 |
| TRS | TRS | 979/1018 |
| full | TRS | 979/1018 |
| TRS | full | 978/1018 |
| compensated | full | 946/1018 |
| full | compensated | 946/1018 |
| compensated | compensated | 928/1018 |
| unscaled | unscaled | 929/1018 |

70/76 models have all auxiliary matrices agreeing with full composition. The modest increase under TRS is not evidence of engine parity; it comes mainly from chr_rabbid_01_rig, whose residuals are near the threshold. The known Teensie and other inverse-reference exceptions remain. Rayman (58 records): full 58, compensated 25. Murfey (28): both 28. Wood scaffolding D (7): full 7, compensated 1, all 19 bones mode 1. Seabreather high-poly (24): full 24, compensated 19. This last group, and Rayman, make blanket compensation particularly unsuitable as an interpretation of the MMB embedded reference transform.

## Decision

Do not assume that modes 1/2 map directly to Blender FULL/NONE, nor that the authored MMB reference pose is computed by the playback evaluator. Preserve the separately recovered fields and reference precedence. Next useful discriminators are the general playback consumer (or equivalent modern runtime), and exact animated reference samples containing nonuniform parent scales and rotated children. No changes to importer or rig defaults; no native Blender/game execution. No executable or game asset bytes committed.
