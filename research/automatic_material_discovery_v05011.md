# Automatic native material discovery (v0.50.11)

The importer now defaults to discovering native material graphs for selected MMBs. Graphs are candidates, not filename-derived material profiles. Matching requires an explicit MeshSkinned ModelFile/MeshName target, with full resource identity when an extracted native path is known. Flattened exports require unambiguous target identity. Conflicting records are not silently selected. Proven identical duplicate sections share an assignment only after comparison of all decoded geometry, skin and morph fields. Original BV2 records, graph and shader hashes, and per-target provenance are archived in a Blender Text datablock.

## User workflow

- Archive browser: leave Related resources and Discover native materials enabled; select the character or model, review the resources and retain available gear/visuals graphs, shader sidecars and texture dependencies. Gear discovery includes skn_<family> candidates as well as the existing related-resource traversal; exact target records select the material.
- Extracted MMBs: keep original resource directory paths (steambot/... and snowdroprepos/...) under one root, or set Extracted resource root. Alternatively put matching graph and shader sidecar files in the local character folder for flat exports. The graph override and texture directory override still work. MMB and DDS alone do not contain the material graph, so unsupported assignments report diagnostics rather than guessing from filenames.
- Exact native resource texture paths, unique case-fold path resolution and exact converted PNGs precede flattened unique-basename fallback. Native trees do not fall back to another resource with the same basename unless the user supplies an explicit flattened texture root.
- The import summary reports sections with image texture nodes, not original shader parity. Inspect source_material_summary and source_material_warnings collection properties for details.

## Validation

Production add-on was tested in portable Blender 4.5.17 using original models/textures and original part 14/16 graph resources, plus the standalone suite. All four native cases passed:
- Classic Rayman: 8/8 native textured sections, all linked base color, zero warnings.
- Classic Rayman costume shop: 8/8, linked base color, zero warnings.
- Murfey: 7/7, linked base color, missing shared default grey color and neutral material textures reported.
- Standard Rayman body/hair: 10/10 native textured sections; two duplicated sections share proven-identical assignment, one unresolved dynamic hair UV transform reported.

228 standalone tests run: 226 passed, two optional Zstandard backend tests skipped. Real TOC archive planning verified both the Classic gear graph (31 plan resources) and Murfey visuals compound (42), and available shader sidecars. Full interactive browser import and rendering/visual shader parity were not tested. Native material regression gate: tests/blender_material_discovery_gate.py, arguments repository-root extracted-root all. No original game resources distributed. General material interpreter still covers known shader families; graphs with external, dynamic or ambiguous targets may require manual selection. No skeleton, animation or geometry algorithms changed.
