# Source-routed hair detail and sheen (v0.50.14)

Based on v0.50.13. Surveyed original available character shader graphs in
WEST parts 14/15/16/61/62: 29 successfully decoded character shader
graphs; a broader scan of 276 relevant visuals/gear graphs yielded 2293
material-target records (not unique characters or necessarily live variants).

## Source routes

Four standard hair graph variants share the same local wetness HLSL and
live metadata roughness/minimum-reflection outputs. The Hair Maps UV1 G
channel interpolates Roughness +/- 0.15 and Specular +/- 0.02, then
saturates roughness and clamps reflection to [0.02,0.08]. The AO variant
multiplies the pre-wetness color by saturate(AO UV2.R + 0.5). The metadata
color uses a literal floor of 0.001 in the observed variants. The
existing compact float interpretation remains a corpus-supported
hypothesis; raw source constants are retained. Shader function and
connection recognition is bounded, not filename based.

HairApplyWetness: source material Wet is used if statically resolved;
otherwise dry preview with a diagnostic. Environment rain is explicitly
zero in the preview. Color, roughness and minimum reflection follow the
observed HLSL. Blender's dielectric IOR maps the source minimum reflection
to an approximate F0; Principled anisotropy remains a preview, not the
source R/TT/TRT BRDF. The original hair.h in part 0 contains the
simplified Marschner equations, but no caller or runtime light sampling
was established. Four standard local histogram compounds contain the
same unresolved typed-float integer 15; direct root-tip blend retained.

Two single-color/material shader graphs recognize the source Sheen
function and its view-direction, decoded normal, Color.RGB, and Material.B
routes. Implement the color blend, including the optional diffuse
multiplier and B mask, not Blender's cloth sheen lobe. Actual camera ray
stands in for engine LOD camera; general character wetness is not
reconstructed. Multi-layer texture variants remain unsupported.

Six graphs have recognized EmiCalc source functions feeding metadata
Emission Visible, but none has the metadata emission output connected
to ObjectResult2. Preserve this observation; do not turn on emission
based solely on input names or shader names. This is a statement about
observed graph connections, not proof of runtime emissive behavior.
Thin transmission remains source metadata, not glass or diffuse cutout.

## Native validation

Blender 4.5.17 (portable Linux build 2f5ec98689b8), normal exit after
clearing inherited allocator settings. Real Rayman body and hair with
original visuals/shader graphs and original converted texture samples:
10/10 textured sections, 4 hair detail connections, 1 clothes sheen
connection. Four dynamic Wet inputs report dry-preview fallback, one
dynamic hair UV transform and disabled eye POM reported. No actual
game runtime comparison or full character beauty render.

12 Cycles 32-bit linear EXR numerical renders on synthetic planes:
four hair roughness/reflection cases, four color/AO/wetness cases,
four sheen cases (oblique angles, masks, diffuse multiplier). Max
absolute channel error 5.78e-8 against independent scalar stages.
Initial measurement used Raw/denoising settings and did not pass;
revised gate disables denoising, leaves linear EXR output, and reruns
all cases. 225 tests (223 passed, 2 optional backend skips) using
the archived 769ab48 standalone suite plus 5 new tests against
current production code; not a re-run of the complete v0.50.13 suite.

Native gates:
- blender -b --python-exit-code 1 --python tests/blender_surface_extension_gate.py
- blender -b --python-exit-code 1 --python tests/blender_hair_sheen_import_gate.py -- extracted-root

No game asset bytes in the source changes or release.
