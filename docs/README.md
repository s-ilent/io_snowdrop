# Documentation

Use this directory for current format and architectural contracts. The research directory retains original, dated-by-commit evidence; it is not a second current specification. Update the relevant contract and backlog when implementation or evidence changes, and preserve the original research report. Separate structural decoding, interpreted semantics, mathematical tests, native Blender acceptance and original-game visual equivalence.

| Topic | Reference |
|---|---|
| Installation and usage | [README](../README.md), [extractor](EXTRACTOR.md), [workflow](WORKFLOW.md) |
| Resource store and proposed browser | [Database](RESOURCE_DATABASE.md), [Blender browser design](BLENDER_BROWSER.md) |
| Binary formats and invariants | [Format reference](FORMATS.md) |
| Data-driven extension and conversion | [Architecture](ARCHITECTURE.md) |
| Known gaps and acceptance scope | [Implementation backlog](../IMPLEMENTATION_BACKLOG.md) |

## Evidence index

- Archive/model: [character import](../research/character_import.md), [MMB01 rigid](../research/mmb01_rigid_skin.md), [GPU rigid](../research/mmb02_gpu_rigid_skin.md), [LOD header](../research/mmb03_lod_header.md), [MMB22](../research/mmb04_version22.md), [MMB23](../research/mmb05_version23.md), [vertex schema](../research/mmb06_vertex_schema.md), [logical LOD](../research/mmb07_logical_lod.md), [properties](../research/mmb08_property_blocks.md), [meshlets](../research/mmb09_meshlets.md), [adjacency, bounds and tangent](../research/mmb10_12_gpu_layout_tangents.md).
- Rig: [assembly](../research/assembly.md), [shared skeleton](../research/shared_skeleton.md), [auxiliary transforms](../research/rig01_02_reference_transforms.md), [affine rig](../research/rig02_04_affine_plan.md), [presentation](../research/blender_presentation.md).
- Animation: [container and binding](../research/anim01_binding.md), [ACL](../research/anim02_acl5.md), [Actions](../research/anim03_actions.md).
- Graphs and morphs: [BV2](../research/doc01_morph03_bv2.md), [native bindings](../research/morph03_mat01_native_bindings.md), [material plan / facial stage](../research/mat01_03_facial_stage.md), [drivers](../research/morph03_facial_drivers.md), [source-first import](../research/source_first_v042.md).
- Textures and shaders: [STF2](../research/stf2.md), [real textures](../research/real_textures.md), [full mips](../research/full_mips.md), [eyes](../research/eye_surface.md), [hair](../research/hair_surface.md).
- Native evidence: [local acceptance procedure](../research/local_validation.md), [v0.35 report](../research/local_validation_v035.md), [v0.49 report](../research/local_validation_v049.md), [FBX](../research/local_fbx_validation.md).
