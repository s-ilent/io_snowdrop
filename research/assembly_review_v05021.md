# Source assembly review v0.50.21

This implements a conservative assembly planner and variant review in the
Blender SDF browser. It uses the original typed mesh-node ModelFile fields
and retains graph/node/mesh identities and incoming pins. Dictionary strings
and filename matches locate candidate documents but cannot establish model
membership. The same bounded archive traversal used for material extraction
collects the evidence, avoiding an extra full graph pass.

Model groups list all indexed models even when no conventional main exists.
Separate graph definitions remain separate selectable choices. Costume
definitions use their exact main or shop gear collection; an incomplete or
undecodable gear collection is not treated as complete. A source choice
can be applied with Select referenced models. Only the ready dependency-candidate closure of the chosen source graphs
and models is checked, with exact explicit costume metadata retained.
Unrelated variants and their texture dependencies are excluded; referenced
child graphs may be extracted without participating as independent material
definitions. Explicit extra graph choices outside the closure are respected. Users may explicitly change any checked files afterward.
Incomplete assemblies cannot be applied as a whole; explicit partial
selection is still supported. Imported collections retain actual model
and graph selection provenance.

Visibility is NOT evaluated. Multi-model sets outside a conventional
same-directory body/hair/clothes family and explicit visibility fields
are review-only. For a model group with a known main family, automatic
selection requires a unique exact matching source set; ambiguous graphs
are not silently ranked. Existing conventional fallback remains clearly
diagnostic when source evidence is absent. Ambiguous source choices clear
the default model selection, even if only one alternative is available. A costume's complete unique
simple gear set can be selected by default. The source graph proves
membership, not simultaneous visibility, and the UI explicitly says so.
No engine execution, arbitrary skeleton merge, or guess at Teensie
outfit defaults. Explicit model path and raw file extraction remain.

Original survey cases in character_usability_survey_v05010.md and
skeleton_union_v05020.md motivate this change. Native original-asset
browser acceptance and source visibility selector evaluation are pending;
synthetic tests exercise graph membership, variant isolation, missing
parts, scope, and browser review. No proprietary assets are included.
