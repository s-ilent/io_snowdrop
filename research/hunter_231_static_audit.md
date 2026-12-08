# Hunter 2.3.1 static interoperability audit

Inspected supplied Hunter-v2.3.1.zip, containing hunter.exe (7,943,168 bytes; SHA256 5b27a0593157203c1512a4836ed0168bd73b9265865c68b81f4c6290eeb87372). Native PE32+ x86-64, Rust/MSVC ecosystem (embedded Rust/Cargo and porterlib paths), no CLR header, no supplied PDB. No execution, no copied implementation. Used objdump disassembly and PE exception-directory function ranges, not a full decompiler. RVAs below apply only to this exact binary, preferred image base 0x140000000. 8,713 runtime function entries, not necessarily distinct source functions.

## Relevant functions

Rust source-location records and direct references identify these regions:
- binary_values.rs: 0x4f060–0x4f2ed, 0x4f2f0–0x502f6, 0x50300–0x51247.
- Binary-value entry at 0x516a0 recognizes FF BV2 and FF BVM. BV2 uses low-two-bit compact integer mode and checks decoded header value 4 (equivalent to observed 0x10 byte); BVM uses high-two-bit length mode, low-six-bit first payload. This is a separate serialization dialect, not proof of legacy BVM mesh support. Record dispatcher 0x50300 uses a compact 0–13 case index, but normalization and type meanings need further independent validation.
- model_asset.rs: 0x49ad0–0x4d014, 0x4d020–0x4e4e7.
- material_asset.rs: 0x53240–0x5472f.
- animation_asset.rs: 0x54c10–0x56a2c, 0x56a30–0x5a4ad.
- ANIM dispatch 0x5fde9–0x601c7 compares channel codes at header offsets 0x18, 0x1c, 0x20 against (2,5,2), selects 0x54c10 for that tuple, otherwise 0x56a30. Alternate path recognizes DTRA, DROT, DSCA, TRAD, ROTD, SCAD, TYPE, PRNT, TRAI, ROTI, SCAI, NAME. This is a branch observation, not proof of successful support for all alternate encodings.

## Independent original asset checks

Using original user-supplied WEST TOC and available parts, the earlier 0.15 archive extractor (libzstd) read headers of all 2,748 complete indexed ANIMs: 477 v22 and 2,263 v23 with (2,5,2), five with (0,0,0), three with (3,6,3). No extraction errors. The latter eight account for the known envelope rejections.

Original chr_murphy_01_rig_realtime.anim, part 61, 10,254 bytes, SHA256 49483cb67aa7af34bc7bbbd5e1dbc665f79efb617d35e58148cfa646dcb0e2df: version 22, two frames, 188 bones, channel codes (0,0,0). At offset 44 six u32 values (0,0,188,188,4,3034); TYPE at 68, PRNT 260, DTRA 640 (188 float3), DROT 2900 (188 float4), DSCA 5912 (4 float3), TRAI 5964, TRAD 6344 (empty), ROTI 6348, ROTD 6728 (empty), SCAI 6732, SCAD 7112 (empty), NAME 7116, PART 10154. Translation and rotation selectors all high bank with consecutive indices 0–187. Four scale selectors high bank, remainder 0xffff -> identity. Independently parse MMB bone header (188 names, column-major local transforms, parent indices); all names/parents and all translation components exactly match. Quaternion norm squared maximum deviation 2.301e-7. Reconstructed TRS matrices compared to MMB: maximum component error 1.598e-5, median 7.153e-7. This supports the constant-bank interpretation for this actual reference pose, not all raw animated data.

Other (0,0,0) clips: minotaur, skeleton, teensie reference poses and 103-frame cin0180_sq010_sh120_chr_bluedragon_realtime4. Blue dragon has nonempty TRAD/ROTD/SCAD, so do not implement only constant poses and claim full raw ANIM support.

All three (3,6,3) files independently extracted: chr_luchador_enm_gen_lvl_nrm_loco_run_01 (315 frames, 214 tracks), chr_movinggroundcreature_01_rig_realtime (1 frame, 30 tracks), wood_scaffolding_a_collapsanim (71 frames, 28 tracks). Same TYPE/PRNT/selector framing, sized compressed blob with 0xAC11AC11 magic, serialized version 10, track type byte 12, embedded frame counts/rates match outer headers. Existing ACL5 decoder instead accepts 0xAC10AC10 and version 5. Prefer public ACL implementation/specification for this newer variant, not copying Hunter's decompression code. No sample decompression of version 10 attempted.

No evidence from this pass of Hunter evaluating procedural eye-control graphs. Graph export comparison may help but is not proof of runtime blink or spring semantics. No production changes, no Hunter executable, disassembly or game asset bytes committed. No full decompilation or dynamic execution performed.
