# Snowdrop Blender Tools — v0.17.0 (experimental)

Modern MMB24 character importer, targeting Rayman Legend Untold. No game files are distributed. Research credits: Gh0stblade and Petrgold's original Rabbids Noesis importer; SnowplowCLI and Switch Toolbox for archive-format references. This modern importer is independently implemented; the earlier legacy importer and research remain in the separate development bundle.

## Install

Zip the `io_snowdrop/` folder (with the folder itself at the archive root). Install from Disk in Blender 4.5+ Preferences → Add-ons. Enable Snowdrop Blender Tools. File → Import → Snowdrop Character (.mmb). Select matching body and hair in the same file browser selection to create a shared armature; exact duplicate sections across files are suppressed by default (disable Deduplicate identical sections to preserve both). models with differing skeletons must be imported separately. Select physical LOD 0 for highest detail. A section lacking the selected physical LOD uses its last physical LOD. Default orientation is Y-up to Z-up; source axes can be retained. Source UV values are not flipped; visual parity is unverified.

The armature represents the neutral mesh bind space, using inverse-bind pivots and rigidized bases. Source affine bind matrices and local transforms remain available on bones. Non-palette bones use embedded skeleton transforms. Native Snowdrop default pose, scaled/sheared rest transforms, facial corrective drivers, animation and morph textures are not implemented. Shape keys use experimental direct half4.xyz deltas; disable them in the importer if desired.

## Materials

A Principled BSDF material is created per mesh. Select a directory containing extracted textures. Rayman 01 head and clothes use tentative filename matching for diffuse textures (`raymanbody_d.dds`, `rayman_clothes_d.dds`). All other assignments can be explicitly specified in `snowdrop_materials.json` in the texture directory, for example:

```json
{
  "msh_head": {"base_color": "raymanbody_d.dds", "normal": "head_normal.png"},
  "chr_rayman_01_rig_realtime:msh_clothes": {"base_color": "rayman_clothes_d.dds"}
}
```

Use already converted conventional RGB tangent-space normal maps and scalar roughness/metallic maps for the optional roles. Packed material and normal channels are not inferred. Actual textures are not present in the supplied model archive parts. The separate STF2 texture tool below supports validated highest-mip plans; actual game payload validation is still pending. DDS filenames fall back to corresponding PNG files if no DDS match exists. Ambiguous/missing images are logged, and no arbitrary match is selected.

## Extract models from local archives

`python snowdrop_extract.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01_rig_realtime*.mmb' --report extraction.json`

The extractor uses libzstd (a system shared library); only observed WEST v43 codec 19 and raw chunks are supported. Install part filenames must be alongside the TOC or passed with `--archives`. The command extracts only matching models, never overwrites existing files, and reports missing parts.

## Validate

`python -m unittest discover -s tests -v`

`blender -b --factory-startup --python-exit-code 1 --python tests/blender_smoke.py`

Run these scripts locally; the automatic workflow has been removed. The previous synthetic Blender 4.5.0 test passed, but the current version has not been tested inside Blender. Real-character Blender validation is still outstanding. The standalone tests cover synthetic data, and the private local corpus was audited separately: 22/36 complete models decode all available LODs and produce rest frames. This includes realtime/worldmap Rayman, costume-shop body and hair, costume 04 and 12. 14 models remain unsupported. No asset binaries are included. No claim of real-character visual parity until the real model checks pass.

## STF2 textures (experimental)

The 12 Rayman 01 textures have validated metadata plans and all their highest mips are in install part 370. Only that archive is needed for this deliberately single-mip workflow. With libzstd and optional Pillow installed:

```sh
python -m pip install Pillow
python snowdrop_dds.py /path/to/sdf.sdftoc extracted --include '*chr_rayman_01/textures/*.dds' --allow-bc1 --png --report texture_report.json
```

Use `--inventory-only` to inspect the plans without archive data. Omit `--png` to retain the original compressed block data in a reconstructed DDS. BC1 is inferred for four textures; the flag explicitly enables those candidates. Legacy DXT1 headers do not retain an sRGB flag; set image color space by usage. BC4 and BC7 carry explicit DXGI IDs. No channel swizzles, packed-map interpretation, small mip chains, arrays or morph texture reconstruction. Only synthetic blocks have been tested through Pillow. See [STF2 notes](research/stf2.md).

### Local character validation

`blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- body.mmb hair.mmb [texture_dir]`

For Rayman 01 realtime body and hair LOD0, this checks 10 unique sections (12 source sections), 250 bones, 42 shape keys, and evaluated rest/morph/skin coordinates. Local standalone tests: 22 passed. See [assembly notes](research/assembly.md) for actual data checks and the preserved corrective morph outlier.

For the detailed offline acceptance procedure, fixture hashes, numerical tolerances, and reporting requirements, see [Local Rayman acceptance](research/local_validation.md). The expanded character gate accepts `--report` and `--save-blend` after its positional arguments. No automated CI is used.
