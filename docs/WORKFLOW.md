# Extraction and local validation

Use Blender 4.5+ and ordinary Python with NumPy, system libzstd for the local archive extractor, Pillow for PNG conversion. Game assets and test outputs stay outside the repository.

## Prepare

```sh
python snowdrop_extract.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01_rig_realtime*.mmb' --report extraction.json
python prepare_rayman.py /path/to/sdf.sdftoc rayman_ready
python snowdrop_dds.py sdf.sdftoc extracted --include '*chr_rayman_01/textures/*.dds' --allow-bc1 --png --report texture_report.json
```

The one-command Rayman workflow requires the local TOC and archive parts 62, 237 and 370; it refuses an existing output folder. Full mips require 318 and 370; use --full-mips without --png. For native material graphs, extract the desired visuals .mcompoundnode and adjacent matching .mshadergraph files (observed Rayman defaults in part 14). The addon accepts explicit graph paths and texture directories; it is not an archive browser.

For local texture overrides use `snowdrop_materials.json` in the texture directory, with model-stem:mesh or mesh keys, and roles such as base_color, normal, roughness, metallic. For normal use conventional RGB maps when explicitly overriding; native packed maps use separate roles. See [architecture](ARCHITECTURE.md) for preview profiles.

## Gates

```sh
python -m unittest discover -s tests -v
blender -b --factory-startup --python-exit-code 1 --python tests/blender_smoke.py
blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- body.mmb hair.mmb texture_dir --report neutral.json --save-blend neutral.blend
blender -b --factory-startup --python-exit-code 1 --python tests/blender_affine_gate.py -- body.mmb hair.mmb
blender -b --factory-startup --python-exit-code 1 --python tests/blender_affine_gate.py -- teensie_ride.mmb
blender -b --factory-startup --python-exit-code 1 --python tests/blender_action_gate.py -- clip.anim body.mmb hair.mmb
blender -b --factory-startup --python-exit-code 1 --python tests/blender_facial_gate.py -- visuals.mcompoundnode clip.anim body.mmb hair.mmb --textures texture_dir --all-samples
```

Repeat facial gate with --raw-axes. Test native material import both with and without adjacent shadergraph files, save/reopen and verify source Text schema and counts, unresolved diagnostics and unchanged geometry. Native material/driver/source archive gate is still pending. Detailed fixture hashes and expected neutral counts in [local validation](../research/local_validation.md). v0.35 + Codex fixes accepted 117 tests, Rayman 450 affine bones and Teensie Ride 214 bones, eight clips / 503 samples; see [report](../research/local_validation_v035.md). Later changes require rerun. Do not report unexecuted gates as passing.

## FBX

Keep master .blend and extracted inputs. The user-provided native report confirms model counts, UVs, morphs and embedded texture round-trip. Export one baked Action per file with explicit scene range, add_leaf_bones=False, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False. FBX loses custom source metadata and original driver/shader graphs. Evaluated signed facial weight export and affine deformation parity after round-trip need separate validation. See [FBX report](../research/local_fbx_validation.md).
