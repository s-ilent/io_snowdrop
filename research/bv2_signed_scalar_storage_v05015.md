# BV2 signed scalar storage and root-to-tip histograms (v0.50.15)

## Source finding

The BV2 stream's outer word modes carry 6, 14, 30 or 32 payload bits
(total storage 1, 2, 4 or 5 bytes). The two low atom bits distinguish
integers, compact floats, strings and object references. The previous
reader kept the unsigned payload but lost its storage mode. Applying a
32-bit sign extension to a narrow signed scalar is incorrect.

The contextual integral interpretation sign extends at the *stored*
word width, then divides by four. Identical raw word 0x3c stored in
one-byte mode (byte f0) has four signed payload bits and denotes -1;
the same raw word in two-byte mode (f1 00) denotes +15. Mode matters.
Examples from real typed float constants:

| Legacy value | Storage mode | Signed scalar |
|---:|---:|---:|
| 15 | 0 | -1 |
| 15 | 1 | 15 |
| 11 | 0 | -5 |
| 4066 | 1 | -30 |
| 4086 | 1 | -10 |
| 3096 | 1 | -1000 |
| 268430456 | 2 | -5000 |

Original available WEST parts 0/14/15/16/61/62: 419 complete shadergraphs
decoded, 2254 explicitly typed float constants (852 integer atoms, 1402
tagged fractional atoms). 96 integral constants change sign with the
storage-aware interpretation. 90 formerly inverted integer min/max
ranges become ordered; repeated actual Slider min/max values 4086/10
become -10/+10. Eight positive 15 atoms use mode 1, while 38 mode-0
atoms previously read as 15 become -1.

**Scope:** Do not sign-extend generic IDs, colors or raw vector/connection
records: e.g. a compound output pin id 3991 would become -105. Preserve
the existing integer view, record identity, table keys, and raw words;
TaggedInt carries signed_value, word and mode. Typed float material
consumers use scalar_literal, and source snapshots retain all stream
word modes. Nonzero manually constructed bare int values do not gain
inferred storage semantics. The previous fractional compact-float
candidate (exponent rebias) remains corpus-supported, not
independently runtime-proven. Compact signed vectors are not changed.

## Hair

All four standard hair shader graphs contain the exact one-byte bias
literal. A fifth Bubbledreamer hair shader has the same literal but its
ShaderInputs includes an unnamed pin (id 217); the normal material
reader rejects that declaration, and the full material route is not
claimed for that variant.

The adapter traces the complete BC and histogram compounds, including
inputs, split, clamps, add/multiply order and typed bias; additionally
requires the resulting factor to reach the named root/tip color lerp.
Unknown/changed graphs remain direct-blend previews with a diagnostic.
With R = Hair Maps UV1.R and authored float2 BC = (position, contrast):

    p = saturate(position)
    c = max(contrast, 0)
    factor = saturate((saturate(R) + p - 1) * c + p)

For p=0.4, c=1 the result is saturate(R-0.2); for eyebrow BC=(0.9,0.4)
the factor is saturate(0.86+0.4R). No guessed root/tip color or
histogram bias. The histogram feeds the existing source root-tip
color mix before AO, wetness, and floor. Marschner shading remains a
Principled approximation; engine wetness/environment and live texture
offsets remain separate limitations.

## Acceptance

Pinned full source archive at bd5f1ba, verified Git tree
0bb1d311399e0ce0b164105e70f64dc7560064df, with the patch overlaid.
245 standalone tests (243 passed, 2 optional backend skips), including
byte-level width/boundary tests, provenance, graph rejection.
Native Blender 4.5.17: all 10 standard Rayman mesh sections textured,
all four hair materials have recovered histogram bias -1, mapped
roughness and reflection. Existing sheen passes. Eight Cycles linear
EXR numerical renders across clipped/unclipped values, authored
position/contrast and boundaries; max absolute factor error
4.768372e-8. This validates the Blender expression, not original
engine shading parity. No actual original runtime execution or
beauty-render comparison in this sprint. Only source and test code
distributed, no game assets.
