# ACL serialization 10: bounded transform reader

Public ACL 2.1.0 headers and compression writers establish the grouped transform layout and serialization version. References: https://github.com/nfrechette/acl/tree/v2.1.0/includes/acl, core/impl/compressed_headers.h, compression/impl/write_stream_data.h, compression/impl/write_range_data.h. The Python reader is independently written. No additional native dependency.

Original assets all use flags 0x23e or 0x23f, trivial defaults, no database or stripped keyframes. Track state bitmaps are channel-major, rotation constants and clip ranges are grouped SoA with partial final groups, vector constants/ranges AoS, rotation format and segment range groups padded to four. Segment bit widths stored directly (31 means raw 32). Zero bit rate means segment-local constant represented by 16-bit normalized clip-range coordinates. Segment payload is frame-major, then channel-major, then track order. All counts, segment bit totals, offsets, hash, size and 15-byte trailing pad validated. Unsupported layouts reject. Source snapshots preserve the compressed payload, states, ranges and segment records.

Actual extracted samples using exact current ANIM and patched ACL dispatch:
- chr_luchador_enm_gen_lvl_nrm_loco_run_01: 315 frames, 214 bones, 19 segments, 67410 bone samples; rates 0 through 18.
- wood_scaffolding_a_collapsanim: 71 frames, 28 bones, four segments, 1988 bone samples; rates 7–15,17–20.
- chr_movinggroundcreature_01_rig_realtime: one frame, 30 bones, constant-only, scale absent.
All 69428 bone samples finite, normalized quaternions; all source snapshots serialize with nonfinite JSON rejected. Actual data does not exercise raw 32-bit segment samples. No upstream C++ decoder compiled or executed: direct network access unavailable. Public layout correspondence and real-asset sweep are not independent native decompression parity.

Movinggroundcreature model header from part 62 (complete geometry part 236 unavailable) has identical 30 bone names and parent indices. 27 local matrices agree within 7.2e-7 component error, right eye differs by 0.000565 (drop-W near 180 degrees), and lower legs differ by 0.055597 / 0.116583; those rotations are encoded as default identity in the clip, unlike model locals. Preserve clip values; do not substitute model rest rotations. Earlier fixture MMB header reader used for this comparison. All 20 targeted legacy ACL/ANIM/source/raw tests passed on local fixture (not the full current suite). No native Blender validation or proprietary game files committed.
