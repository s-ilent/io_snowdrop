# Source assembly review v0.50.21

This implements a conservative source-backed assembly planner and variant
review in the Blender SDF browser. Typed mesh-node ModelFile fields establish
membership; graph/node/mesh identities and incoming pin associations are
retained. Dictionary references and model/folder name matches only locate
candidate documents. The bounded archive traversal collects the evidence
while following graph dependencies.

## Selection and dependency policy

- Model groups list every indexed model, even when no conventional main is
  found. Model stem search identities find separately named component graphs
  (Seabreather body/head/tail) and folder spelling variants (Grand Minimus).
- Different graph definitions remain separate. A costume definition uses
  its explicit main or shop gear collection. A missing or empty decoded
  gear graph cannot be treated as a complete assembly.
- Apply a choice in Review to check its core models and ready graph-reference
  dependency candidates. Optional skeleton-controlled props stay unchecked.
  A model is optional only when all its explicit targets are driven at pin 0
  by the observed named character_prop_visibility_by_skeleton compound.
  No default runtime visibility value is inferred. Missing optional props
  do not block the core; missing core models do. All resources remain
  manually selectable, including the optional models.
- Material discovery uses the selected source graph definitions rather than
  every dependency compound. Explicit extra graphs outside that choice's
  dependency closure remain respected. Actual model, extracted graph and
  material graph paths, applied choice and matching candidates are stored
  in the imported collection.
- Automatic defaults are conservative. The exact conventional main visuals
  or gear resource is a context hint, not a source of membership; it can
  distinguish a playable body/hair set from world-map clothing. Otherwise
  require an unambiguous conventional family. Availability cannot make
  multiple alternatives unique. Nonconventional multi-model sets and
  explicit visibility fields require review. If source choices are
  ambiguous, leave models unchecked; if source evidence is absent, retain
  the conventional fallback with a diagnostic.
- Explicit model paths and raw extraction remain available. This is not
  graph execution, arbitrary retargeting, or an automatic evaluation of
  section visibility. Shared skeleton compatibility is still enforced by
  the actual model importer. The standalone Qt extractor UI is unchanged.

## Corpus acceptance

Original WEST TOC and available parts 0,14,15,16,40,60,61,62,74,75,235,237,
318,370 (15 files including TOC). Reviewed all 144 indexed character groups,
334 indexed model paths, no planning exceptions. 132 groups expose 311
source-backed choices; 96 choices have all core models available. 36 groups
receive an unambiguous source-backed default with the available archives.
97 choices require review, 8 conditional-prop model occurrences across
choices. These counts are candidate inventory, not proof of authored
visibility or complete dependency availability. The 12 groups without
decoded choices preserve manual model selection.

Selected survey observations:
- Standard Rayman: explicit main body/hair; shop and world-map separate.
- Barbara main visuals: body/hair. World-map graph adds clothes. Shop gear
  references its own body/hair pair. Original mesh parts are unavailable
  in this archive subset (separate extracted fixtures exist).
- Betilla: original body/hair reference set; geometry part 233 missing.
- Skeleton: main visuals references body, moustache and hat B; section
  visibility selectors unresolved, so review is required.
- Seabreather: four separate graph choices (high-poly plus three realtime
  components). No automatic concatenation or high-poly default.
- Teensie: 17 source choices; generic visuals includes 13 references.
  Named prince UAF references five core models plus a skeleton-controlled
  rope. The generic graph's outfit/section selectors remain unresolved.
- Grand Minimus 06: normalized model stem finds both gear graphs despite
  folder spelling. Shared base-character components are explicit; review
  required. Cross-character membership is not inferred from directory names.

## Native Blender acceptance

Blender 4.5.17. tests/blender_source_assembly_gate.py exercises actual
BrowserSession.review, registered apply_assembly operator, source-scoped
archive extraction and browser import with original models. Six choices
passed (model count, one armature, source controls, actual model and graph
provenance); material coverage was inspected.

| Assembly | Models | Controls | Mesh sections | Native assignments | Textured | Checked resources |
|---|---:|---:|---:|---:|---:|---:|
| Rayman main | 2 | 250 | 10 | 10 | 10 | 24 |
| Rayman shop | 2 | 239 | 11 | 8 | 10 | 26 |
| Skeleton | 3 | 94 | 9 | 9 | 0 | 12 |
| Seabreather body | 1 | 27 | 1 | 1 | 0 | 7 |
| Seabreather head | 1 | 44 | 3 | 3 | 0 | 8 |
| Seabreather tail | 1 | 7 | 1 | 1 | 0 | 7 |

Original texture parts unavailable for Skeleton and Seabreather; missing
textures are diagnosed. Rayman shop has three sections without a native
assignment and one without an image. No viewport appearance, original
visibility evaluation or interactive modal acceptance asserted. The
original-asset gate requires external assets; no proprietary bytes
distributed. Standalone suite: 282 tests, 280 passed, two optional
Zstandard backends skipped. 23 added assembly tests, including a real
synthetic BV2 plus archive planner/extraction test. Next: source visibility
and per-section variant state, then rig-aware animation browser.
