# Eye POM and Fresnel previews (v0.50.13)

Original shader evidence: `px_character__eyes.mshadergraph` routes POM UV output
4 to Material and the iris Normal sampler; clearcoat Normal is explicitly UV0,
Color uses default UV0, and an additional UV0 Normal sample provides AO.
The height output 5 drives `height < 1`. The boss-eyes variant has unsupported
POM inputs and is not automatically converted.

## Optional eye preview

Both import paths expose Eye parallax preview scale (default 0). Positive values
multiply the authored Parallax constant; the original runtime environment
multiplier is unknown. No guessed default. An enabled preview builds a labelled
frame of ordinary Blender nodes: 12 fixed ray steps, first crossing, linear
refinement, final Height.R sample. No new image or group datablocks. UV0 color
and clearcoat normal remain undisplaced; the iris normal and material texture
use the displaced UV, with the mask evaluated at the intersection. The
previous approximation of normal strengths and unit coat weight is retained.
Corrected deformed tangent frame, original corner handedness and UV inversion
are used. Grazing/backfacing rays (N dot V <= 0.05) are disabled for stability.
This does not reproduce the adaptive sample count, distance fade, temporal
noise, depth output, shadowing or complete Snowdrop eye BRDF.

## Fresnel opacity and thin transmission

Original `px_transparent (character)__const_fres.mshadergraph`:
`Alpha * saturate(lerp(Fresnel_InOpacity,Fresnel_OutOpacity,
smoothstep(1-Fresnel_Amount,1,1-saturate(dot(N,V)))))`.
Verify the nested camera-vector and tangent-normal group shape and normal
literal before recognizing. Blender uses camera-facing surface normal and
incoming direction; LOD camera position, refraction and original lighting
are not reconstructed. A static positive Amount <= 1 and resolved input
values are required. Unknown input values remain diagnostic.

Original thin-translucent shader: output 1012 receives metadata average
result transmission opacity. Visible input 110 is
`saturate(1-Material.A + smoothstep(-0.1,0.1,dot(N,toSun)))`.
This is distinct from diffuse/cutout alpha. Preserve the route and warn;
do not assign packed A directly to Blender glass/transmission. The source
normal choice is frontface-dependent and the environment sun is unresolved.

The three available hair shadergraphs share a root-to-tip histogram bias
encoded as a typed float whose atom is decoded as integer 15. Its meaning is
still unverified; no guessed histogram or Marschner BRDF replacement.

## Native acceptance

Blender 4.5.17. Native Cycles numerical gates (linear EXR, denoising disabled):
seven POM cases including constant/gradient/wrapped textures, zero shift,
and the oblique camera tangent frame. Max absolute UV/height discrepancy
2.12e-8 versus scalar reference. Three Fresnel angle tests, max absolute
coverage error 3.93e-8. These are controlled numerical tests, not engine
image parity. Four actual characters pass default native material gates
(Classic Rayman, shop, Murfey, standard Rayman). Standard Rayman also passes
opt-in POM native routing assertions; all 10 sections remain textured.
Actual full and close-up Cycles renders with explicit test environment
scale 0.003333333333 (combined authored scale approximately 0.01), and 0.
These demonstrate rendering, not comparison to original game screenshots.
233 passed, 2 optional Zstandard skips (235 total). No game assets packaged.

Reproduce `tests/blender_eye_parallax_gate.py`, `tests/blender_fresnel_gate.py`;
`tests/blender_surface_gate.py -- repo-root extracted-root rayman pom`;
`tests/blender_character_render.py -- repo-root extracted-root rayman output.png 0.003333333333 close`.
