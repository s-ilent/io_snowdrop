# Local native validation: v0.35 baseline plus Codex fixes

Source: user's supplied local Codex report; raw logs/patches and blend files have not been transferred. Exact baseline 61152c57894579e10eb685f8a91828e702a5440f, Blender 4.5.0 Beta 531bc5ca6999, Python 3.11.11, NumPy 1.26.4, three local files modified (+29/-2). Original two model hashes match. Reported results:

| Gate | Result |
|---|---|
| Standalone | 117/117 PASS |
| Blender smoke | PASS |
| Neutral bind/texture | bone 2.7359e-5, rest 2.434e-7, UV 5.960e-8, tangent 0 |
| Rayman affine | 250 controls + 200 deform helpers; pose 4.16e-5, vertex 7.16e-7 |
| Teensie Ride affine | 99 controls + 115 helpers; pose 8.18e-5, vertex 3.97e-7 |
| Affine shape-key deformation | rest 5.377e-7, posed 5.498e-7 |
| Actions (8 clips) | 503 samples, 31/31 checks, maximum vertex 3.42e-5 |
| Raw axes | vertex 9.03e-7 |

Actions: reference 2/1 frames/segments, angry_a 37/2, helico_uturn 14/1, loco_run 134/8, loco_jump_stand 81/5, kungfoot_defeat 384/23, acting_ready 445/27, igs0800_010 600/37. The last clip has deep face bone matrix error 1.60e-4 at four samples; reported stored rest orthogonality error 5.4e-5 is amplified by scale. Vertex errors still satisfy the stated 1e-4 threshold. No claim of universal per-bone tolerance or exact game playback. Native Action timing, fractional keys, quaternion continuity, missing-control resets, switching, NLA guard, registered operator and persistence passed. Teensie per-bind helper separation verified. Codex reported 645 parsed of 661 local clips, 16 unsupported; broader 36-model and compiled upstream ACL gates not run.

Carry-forward implementation: the remote importer previously used minimum length .002. Adopt .05 length and initial tail along actual rigid Y axis, rather than changing pose math. Extend existing affine gate with maximum stored rest error <1e-4 and p99 <2e-5; neutral gate checks tangent direction/sign. These are equivalent changes reconstructed from the report, not the exact uncommitted Codex patch. v0.36–0.40 native adapters and the reconstructed fixes require rerun on the new baseline. Do not mark them accepted merely because v0.35 passed.

Visual issue reported: head opaque, eyes/brows apparently occluded. Investigate separately: see eye_surface.md. Native validation outputs remain in Codex's local runs/v035. No CI or asset binaries.
