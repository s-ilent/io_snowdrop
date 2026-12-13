# Cross-character usability survey (v0.50.10)

Tested native Blender 4.5.17 using the working v0.50.10 package and current merger, plus the original WEST TOC, available parts 15/16/40/60/61/62/74/75/237/318/370, and separately supplied Barbara, Murfey, Classic Rayman and standard Rayman model/texture fixtures. This is a usability audit, not a full animation/deformation or material parity gate. No production code changed.

## Catalogue and assembly

The current character index gives 144 groups and 334 model paths. preferred_models resolves 123 groups; 21 lack a default. 57 groups have costume-shop models, 24 with multiple shop models. On the 11 recovered archive parts, 31 groups have at least one complete model and 11 have complete default families. Separately supplied extracted fixtures increase practical coverage. 55 complete model payloads extracted; 54 passed current headers, Barbara 14 shop clothsim rejected (unsupported non-GPU cloth flag). Header success is not a full mesh decode.

The explicit variant field requires an exact native path; the UI shows basenames for at most 12 models and has no family picker. Single-model override preselects only that model, even when associated meshes are present. Multi-model shop groups are not automatically selected. Teensie 01 contains 14 model paths (eyelid, eyes, face, several bodies, props, rope, ride); the current exact naming convention provides no default. Grand Minimus 06 folder includes underscores absent in rig filenames, another no-default case. Do not infer combinations merely from filenames: gear/visual graph relationships must establish assembly/variant semantics.

Native imports, source-pose FULL with compatible skeletons enabled:
- Standard Rayman body/hair: 250 controls, 10 sections, 33902 reconstructed vertices; PASS.
- Classic Rayman: 210 controls, 8 sections, 15045 vertices; PASS both default and explicit texture root. Classic shop: 205 controls, 8 sections; PASS.
- Murfey: 188 controls, 7 sections, 27459 vertices; PASS both default and explicit texture root.
- Globox 03 shop: 53 controls, 2 sections, 2122 vertices; PASS.
- Rabbid: 135 controls, 3 sections, 5004 vertices; PASS.
- Skeleton body: 93 controls, 6 sections, 42496 vertices; PASS. Body + moustache + hat: FAIL, no compatible superset. All shared parents agree; body/moustache share 93 bones with maximum local component difference 1.95e-25, hat shares 12 exactly and introduces def_hat_0_rfx_b. Union = 94 controls.
- Teensie prince only: 312 controls, 3 sections, 1124 vertices; PASS. Prince + face + eyelid: 312 controls, 6 sections, 7528 vertices; PASS. This tests assembly, not a claim these are all source-required pieces (eyes missing from available parts).
- Seabreather body (27), head (44), tail (7): FAIL, no superset. Pairwise shared counts 5,5,4; all shared parent identities and local matrices agree exactly. Union = 68 controls. Need source relationship confirmation and native geometry/Action gates before using union automatically. Highpoly has separate 327-bone rig; do not combine it with realtime.
- Standard Rayman shop body/hair: 239 controls, 11 sections, 34323 vertices; PASS. Two same-name hair_helico sections remain, both hidden by preview. Their equality/intent is not established.
- Fresh Barbara shop repetition did not finish within execution limit; previous v0.50.10 acceptance remains separate.

Conservative union is a candidate extension of the existing merger, not arbitrary reparenting or retargeting. Only source-related components, preserve file-local palettes and original records, reject incompatible shared parent or active local transforms, deterministic topological order and provenance. Skeleton hat and Seabreather are two concrete new gates.

## Material setup and diagnostics

Default standard Rayman import with supplied converted textures in model directory: 9/10 sections with image nodes, 6 with linked base color, zero warnings. Classic Rayman 0/8 and Murfey 0/7 with zero warnings even when explicitly selecting their supplied texture directory. Classic shop 0/8, Globox shop 0/2, Rabbid 0/3, Teensie partial assembly 0/6. These are material node coverage, not appearance or shader parity. Legacy preview rules only target rayman_01. Direct MMB import defaults texture root to first model's directory, not the adjacent textures directory; archive browser does find one common adjacent textures directory, but native graph selection remains explicit. No role mapping means no image lookup or missing-texture diagnostic. Need source-driven material discovery, per-model/section graph targets, exact path resolution, and clear geometry-only vs partially textured import status. Native graphs must not be guessed based on similarly named variants.

Evidence: original part 16 chr_barbara_01_visuals.mcompoundnode explicitly references standard Barbara body and hair and 13 texture path candidates. The available costume-shop graph object references the standard body and a prop, so filename alone is insufficient to establish the shop assembly. Native visuals graphs for Murfey, Rayman, Skeleton, Teensie and Seabreather are indexed in unavailable part 14 in this run. Recover that part for automatic material resolution gates. No test of actual automatic graph selection implemented.

## Animation discovery

1291 distinct available ANIM files selected by path substring barbara/murphy/rayman/teensie, 3624 target-clip combinations using original parser, animation_binding and costume_projection with the corresponding base MMB where appropriate. These are structural binding/projection results (not all sample decode, native Action bake, or original runtime parity). The filename filter includes other characters' clips referencing the target name.

| Target | Named candidates | Direct | Identity wrappers | Reference projection | Other/rejected |
|---|---:|---:|---:|---:|---:|
| Barbara standard | 494 | 466 | 0 | 0 | 28 |
| Barbara shop | 494 | 389 | 0 | 77 | 28 |
| Murfey | 78 | 6 | 62 | 0 | 10 |
| Rayman standard | 554 | 509 | 0 | 0 | 45 |
| Classic Rayman | 554 | 0 | 0 | 509 | 45 |
| Rayman 04 | 554 | 0 | 0 | 509 | 45 |
| Rayman 12 | 554 | 0 | 0 | 509 | 45 |
| Teensie prince | 171 | 100 | 0 | 0 | 71 |
| Teensie ride | 171 | 1 | 0 | 0 | 170 |

Current browser lists text matches globally, evaluates one selected clip at a time, and only verifies projected binding during import. Recommend a target-rig compatibility index/cache, shared base-family animations, explicit compatible/reference-needed/incompatible/unavailable states, with an All toggle and actionable missing-reference message. Avoid auto-retargeting. Provide opt-in scene preview-range/start-playhead synchronization with active Action; existing import_action activates Action but does not set range or playhead (source inspection, no UI interaction test).

## Priorities

1. Source-resolved character assembly and variant picker, including shop families, accessories and complete dependency review; strict geometry-aware skeleton union with regression on hat and Seabreather.
2. Automatic native material assignment, explicit unsupported material/visibility diagnostics, sensible sibling texture root and resource graph resolution.
3. Compatible animation browsing and action preview controls.
4. General source-driven variant visibility; preserve original data and expose toggles instead of silently discarding alternatives. Correct user-facing diagnostics, progress and import summaries.
5. Separate format task: non-GPU cloth flag; do not interpret unsupported cloth as regular meshes.

No native viewport screenshots, full visual material validation, original engine execution, or full geometry/animation regressions were performed for every indexed group. The header scan and binding scan do not prove actual animation or appearance correctness. No proprietary asset bytes committed.
