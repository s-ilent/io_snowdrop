# Material closure (v0.50.16)

## Unnamed shader inputs

Original BV2 shader-input declarations may contain only a numeric `id`, without
a `name`. A scan of all 419 complete `.mshadergraph` payloads in available
archive parts 0/14/15/16/40/60/61/62/74/75/318 found 380 unnamed pins in 112
graphs. Previous shader_inputs accepted 307; the updated reader accepts 419.
Duplicate IDs, missing IDs and non-string non-null labels remain rejected.
Unnamed labels remain null; incoming records and original graph snapshots
retain their IDs. An unnamed texture uses its unique source_texture_<pin> role,
not an inferred semantic. This is declaration acceptance, not shader execution.

All five observed Hair Maps UV1 / Direction Map UV1 shader graphs now trace the
root-to-tip histogram, including the Bubbledreamer variant (bias -1, raw word
60, one-byte storage). Original Bubbledreamer visuals compound resolves ten
material records (eight realtime and two cloth), all six shader sidecars and
zero graph-conversion diagnostics. Part 235 plus part 62 provide the realtime
MMB. Blender 4.5.17 native import gate passes all eight realtime material
assignments, with histogram metadata preserved. Original texture parts
351/352 are not available; all image textures are missing and diagnostics
remain. Cloth part 200 also unavailable. No visual comparison claimed.

Complete standalone suite: 247 run, 245 passed, two optional backend skips.
The native gate uses original external resources; no game assets distributed.

## Bounded hair BRDF feasibility

Reviewed the original part-0 `snowdrop/coreshaders/modules/graphics/bsdf/hair.h`.
It computes the R, TT and TRT lobes for each light using the strand tangent,
view and light directions, longitudinal Gaussian, azimuthal terms, Schlick
Fresnel, color-dependent absorption, elliptical cross-section and rotation.
The TRT path explicitly reuses the TT attenuation as an approximation.
An ordinary Blender material node graph cannot supply an arbitrary
per-light scattering closure with that equation. An emission-based
single-light reconstruction would not behave as a general material under
scene lighting. Cycles' existing hair closures are different models and
substituting them on skinned hair cards would require separate validation.
Retain the current directional Principled preview; do not claim Marschner
parity or add a renderer-specific workaround. Thin transmission and exact
lighting parity are deferred. No hair shading code changed in this sprint.

## Next milestone

Conservative skeleton union for selected source-related components, preserving
file-local palettes and bind transforms, with native skeleton enemy and
Seabreather gates. Follow with automatic assembly and variant selection from
source graph relationships. Material work resumes only for practical import
defects or missing assignments, not lighting parity.
