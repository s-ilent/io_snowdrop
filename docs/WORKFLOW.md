# Import and local validation

## Prepare

Use [the extractor](EXTRACTOR.md) for the usual character workflow. The optional developer CLIs below require the local libzstd library; PNG conversion needs Pillow. Game data and generated outputs remain outside Git.

```sh
python snowdrop_extract.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01_rig_realtime*.mmb' --report extraction.json
python prepare_rayman.py /path/to/sdf.sdftoc rayman_ready
python snowdrop_dds.py sdf.sdftoc extracted --include '*chr_rayman_01/textures/*.dds' --allow-bc1 --png --report texture_report.json
```

The Rayman preparation helper requires local TOC and parts 62, 237 and 370; full mips also need 318. It refuses an existing output folder. Use the addon from the same revision as the extractor. Logical LOD 0, Automatic rig and compatible skeleton subsets are the normal UI defaults. Native visuals graph and resource root are optional; select only compatible model parts. For local texture overrides use snowdrop_materials.json (model-stem:mesh or mesh keys and explicit material roles); see [architecture](ARCHITECTURE.md).

## Lightweight validation

Keep the existing test suite; it is useful for mathematical/software invariants, malformed input handling and previously fixed bugs. Synthetic binaries only exercise the encoded assumptions, not new format coverage. Do not grow an exhaustive synthetic corpus, commit proprietary samples, or require full native acceptance after every change.

```sh
python -m unittest discover -s tests -v
blender -b --factory-startup --python-exit-code 1 --python tests/blender_smoke.py
```

For changes to conversion, use a relevant existing real-asset gate if local fixtures are available:

```sh
blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- body.mmb hair.mmb texture_dir --report neutral.json --save-blend neutral.blend
blender -b --factory-startup --python-exit-code 1 --python tests/blender_affine_gate.py -- body.mmb hair.mmb
blender -b --factory-startup --python-exit-code 1 --python tests/blender_action_gate.py -- clip.anim body.mmb hair.mmb
blender -b --factory-startup --python-exit-code 1 --python tests/blender_facial_gate.py -- visuals.mcompoundnode clip.anim body.mmb hair.mmb --textures texture_dir --all-samples
```

Barbara and Rayman 11 have optional dedicated scripts under tests/. Source persistence has separate save/reopen gates. Use whichever is relevant; a short real-model smoke import is more useful than another artificial format variant. Record exact revision, environment, input identity, result and caveats. Don't report unexecuted checks as passes. The [v0.49 report](../research/local_validation_v049.md) is the last broad native acceptance. Subsequent sample research and a successful user-reported Rayman 11 import are not a comprehensive latest-checkout run.

## FBX

Keep the master .blend and extracted inputs. Export one baked Action per file with an explicit scene range, add_leaf_bones=False, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False. FBX loses source metadata and original driver/shader graphs. Native export evidence and limitations: [FBX report](../research/local_fbx_validation.md).
