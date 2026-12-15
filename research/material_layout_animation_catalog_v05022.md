# Material layout and target-aware animation discovery (v0.50.22)

Newly generated material node trees have deterministic labeled, colored
frames for UVs, textures, packed normal and material routes, opacity, SSS,
hair histogram/detail/tangent, sheen and iris/coat/parallax. Texture role
labels and existing named sockets remain unchanged. Layout itself does
not alter links or socket defaults. Repeated layout does not duplicate
frames. Blender shader groups encapsulate the existing packed AG and
strand direction decoder and optional 12-step POM arithmetic, with
explicit input/output sockets. Groups are editable and independently
created per material use, rather than sharing user-edited group state.
Generated unused groups are cleaned up on import rollback. No game
assets distributed.

Native Blender 4.5.17 standard Rayman (10 sections), original visuals
graph and textures, eye parallax preview scale .00333. Layout gate checks
all top-level non-frame node identities/operations/socket defaults and
links before/after layout, all nodes assigned to frames, distinct
positions and repeated application. Eye with POM: 354 flat shader nodes
to 19 top-level nodes (excluding frames). Clothing 60 -> 25, skin 51 ->
16, hair 66 -> 37 (a variant 73 -> 44). Eight paired Cycles renders of
flat vs grouped AG decoding (normal/strand, with/without nontrivial
tangent correction, two inputs each) agree exactly. Eight POM numerical
cases including grouped tangent-frame route pass; grouped error
1.1920929e-8. This is arithmetic parity, not original Snowdrop lighting
parity. Interactive Shader Editor visual acceptance remains pending.

Animation catalogue scan is explicit and bounded to 2048 matching
indexed clips, 16 MiB per clip and 256 MiB read budget. It validates
ANIM parse, sample decoder construction and direct/identity-wrapper
binding or reference-checked costume projection; exact full-skeleton
ancestor-detached clips are identified as alternate hierarchy, not
compatible ordinary Actions. A successful scan is not full sample bake.
Missing parts and unsupported payloads have separate status. The session
retains one analysis keyed by query and exact source bone names, parents
and reference locals; rescan after adding archive parts. No raw clip
data retained by the scan. Filters apply to that result only. Current
family search remains a user-editable text query; no invented family
relationships.

Actual corpus (661 indexed rayman matches, 554 readable, 107 unavailable,
34,769,877 bytes read per scan): standard Rayman 509 direct, 7 alternate,
38 incompatible; Classic Rayman 509 reference-projected, 45 incompatible.
Classic uses the separately supplied original MMB because archive part 76
is missing. Real Blender browser operator scan on Rayman hub query:
13 direct, six alternate, one missing. Ready and issues filters pass.
Portal-enter Action (58 samples) at start 2.25, 24fps scene: frame range
2..26, playhead 2.25, active preview range updated too. Inactive Action
import preserves the current action and frame range. Programmatic and GUI
fit-range defaults are false.

Standalone regression: 287 tests, 285 pass, two optional backend skips.
Native scripts: blender_material_layout_gate.py,
blender_packed_ag_group_gate.py, blender_eye_parallax_gate.py,
blender_animation_catalog_gate.py. Corpus: corpus_animation_catalog_gate.py.
No new runtime visibility selector evaluation, automatic scale semantics,
or general retargeting. Dedicated Action library selection and interactive
modal UI acceptance remain pending.
