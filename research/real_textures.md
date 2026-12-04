# Real texture validation — v0.18

Both install parts 318 and 370 were supplied. The existing STF2 highest-mip extraction tool recovered all 12 requested Rayman 01 images from part 370. Every image opened in Pillow with exactly the expected dimensions (1024 or 2048 square). Four BC1 candidates produce coherent diffuse/material/AO images, seven explicit BC7 images and one BC4 iris-offset image. This verifies pixel decoding, not a full original mip chain. No texture or game binary committed.

Actual mesh UV triangle overlays (source V increasing downward on image rows) align clothes, head, upper/lower teeth, tongue and eyeballs with the matching atlas regions. Preserve raw UV layers and apply 1-V only at texture sampling. This avoids changing the established geometry gate. Material roles now select the body or clothing atlas accordingly.

For the three hair/card meshes, centroid sampling at source UV0 (wrapped) gives these nonzero alpha fractions for rayman_01_hair_m vs rayman_hair_m:
- msh_hair: 61.38% vs 36.22%
- msh_hair_helico: 60.67% vs 25.52%
- msh_eyebrows: 61.40% vs 0%

The 01 hair texture matches these UV regions much better. Its alpha depicts individual strands. Use it provisionally as transparency and a constant approximate tint; do not use its RGB channels as diffuse. The game hair shader, exact tint, opacity and iris motion remain unresolved. No default texture for msh_helico.

Normal textures have near-identical R/G values (over 97% exactly equal), varying alpha and mostly positive B. These are not conventional tangent-space RGB normals. Packed normal/material/iris maps are loaded as unconnected non-color nodes, preserving channel-packed alpha. No guessed roughness, metallic or normal-channel swizzle is applied. The existing explicit conventional normal map option remains available.

24 local standalone tests passed; Python syntax checks passed. Native Blender testing of the new material nodes is pending. No CI used. The prior pinned character validation can continue unchanged before testing this revision.
