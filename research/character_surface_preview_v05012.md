# Native surface previews (v0.50.12)

Source evidence: 16 original shadergraph fixtures (part 14 and related gear
graphs), plus original shd_texture sampler, shd_metadata average result and
shd_interleaved dither compounds. 13 opacity routes and 6 SSS path expressions
were recognized. No assignment based on shader filename.

## Compact BV2 scalar candidate

The legacy atom view remains unchanged. TaggedFloat retains its raw word.
For explicit float literals, candidate magnitude is `(word & 0x7fffffff) >> 2`;
nonzero magnitude plus 0x30000000 forms IEEE magnitude bits, sign bit 31 is
retained, zero magnitude yields zero. Examples 0x3e000001 -> 1,
0x348f5c29 -> 0.04, 0x42800001 -> 5, 0x4323d70d -> 6.28,
0xb7333335 -> -0.1. This fits Alpha's documented 0..1 slider, SSS path
distance's documented mm and 0..5 slider, hair roughness/specular and eye
normal controls. It is **corpus-supported, not runtime-proven**. Do not
globally reinterpret the existing BV2 scalar view or typed integer atoms.
The material record preserves legacy value, original word and candidate.
Static compound input defaults and literal parent links resolve with bounded
traversal; a connected unsupported operator never falls back to a default.

## Source routes and Blender approximation

- Opacity: ObjectResult2 output alpha traced through the source dither
  compound or overlap group; alpha-only eyes are distinguished from diffuse
  A and hair-map A. Murfey wing shader uses saturate(Color.A) * Alpha.
  Hair overlap HLSL uses material alpha times texture alpha, with vertex
  layer ID affecting dither phase, not opacity. Blender dithered coverage is
  a preview, not the engine temporal dither/refraction implementation.
- SSS: trace exact `PathDistance * Material.A * step(Material.R, 0.008)`
  from object-result pin 1018; the slider explicitly specifies mm.
  Blender uses mask/gate and physical distance, approximating source
  SSS_Color as RGB radius factors. No claim of lighting parity.
- Hair: existing root-tip direct blend; source roughness candidate, original
  specular retained, AG planar direction routed through corrected tangent
  frame to Principled Tangent. Anisotropy 0.5 is an explicit preview choice,
  not an engine value. Root-tip histogram bias, wetness, Marschner lobes
  and dynamic offset remain outstanding.
- Eyes: source Height.R < 1 mask and separate iris/clearcoat normal strengths.
  Blender uses undisplaced UV0 mask and a unit coat-weight preview;
  actual parallax UV displacement, shadow/depth and original environment
  constants are not implemented. No invented environment-scale value.
- Unsupported opacity routes (including constant Fresnel) and SSS variants
  remain diagnostic. Dynamic Classic Rayman gear alpha uses preview 1
  (shop resolves to a static literal); no runtime graph execution.

## Native acceptance

Portable Blender 4.5.17, real fixture geometry/textures and shadergraphs.
Four character imports: Classic Rayman 8/8, shop 8/8, Murfey 7/7, standard
Rayman 10/10. All passed native node/texture coverage assertions, including
the traced alpha connection, SSS weight/scale, hair Tangent and roughness,
eye Coat Normal. Initial rayman run caught the actual Blender 4.5 socket
name Anisotropic, corrected and rerun. This is node-graph acceptance,
not pixel/render comparison.

A separate headless test exercises the actual browser review execute
method with original WEST TOC and archives, including extraction/cache,
graph selection, model import and diagnostic reporting. Rabbid worldmap
graph has sharedStatesById array with 359 entries plus map entries; reserved
Special(0) array holes are skipped and actual IDs are validated. Before
fix, 0/3 textured sections; after fix, 3/3 native textured sections,
zero diagnostics (13 selected resources of 25 planned). This is not
interactive modal UI acceptance. Standalone: 233 run, 231 pass, 2 optional
Zstandard skips. No original game resources in release.
