# Active implementation backlog

Scope: a useful character extraction/import toolkit, not complete Snowdrop engine reproduction. Current baseline v0.50.1 on main; [latest pre-housekeeping implementation](https://github.com/s-ilent/io_snowdrop/commit/e37776888c6aaa906e660830fb05c53491415dca). The [previous detailed backlog](https://github.com/s-ilent/io_snowdrop/blob/e37776888c6aaa906e660830fb05c53491415dca/IMPLEMENTATION_BACKLOG.md) retains historical task IDs, measurements and decisions. Original research documents remain in research/.

## Near-term

| Task | Status / acceptance |
|---|---|
| Stabilization | User reports Rayman 11 import works after addon update. Existing native v0.49 report is the last broad acceptance; rerun only relevant gates on actual local assets when code changes. |
| Distribution | A versioned addon ZIP and a matching extractor package would avoid the observed stale-addon failure. No published packages yet. Avoid expanding setup complexity. |
| Blender-native resource browsing | Initial native dialog and shared backend implemented; Blender/Windows acceptance and wheel packaging outstanding. See [browser guide](docs/BLENDER_BROWSER.md). |
| Character presentation | Improve automatic texture and native graph association when backed by source evidence. Preserve explicit overrides and diagnostics; do not claim game-equivalent shaders. |

## Current capabilities

| Area | Implemented | Remaining limits |
|---|---|---|
| MMB geometry (MMB-01–13) | Observed modern layouts, selected logical/physical LOD, rigid/weighted/static geometry, GPU adjacency, meshlets, cloth flags, multiple colors, float UV/geometry, non-GPU u32 indices | MMB20 only partial corpus; float-primary meshlets opaque; additional unobserved variants; static locator association |
| Rig (RIG-01–04) | Auxiliary records, neutral and affine rigs, per-bind helpers, compatible subset remap, automatic mode | Native attachment transforms, visibility/controller semantics, different poses and arbitrary retargeting |
| Morphs (MORPH-01–03) | Inline morphs, observed facial bindings and drivers | Texture-backed morph data (324/450 samples missing), original runtime arithmetic and additional graph variants |
| Materials (MAT-01–05) | Native graph associations, observed packed-channel routes, eye/hair reference plans | Broad shader variants, exact appearance, generalized automatic material assignment |
| Animation (ANIM-01–05) | ANIM22/23 and observed ACL5, Actions, animation system graph indices, SANI v2 | Other codecs, subframe reference parity, motion databases, root motion, events and game execution |
| Source documents (DOC-01/02) | BV2 records, recursive dependency candidates, Juice syntax, original source records | Fruit schemas, broader graph/layer semantics, exact runtime relationships |
| Physics (PHY-01) | PHYS outer records, convex planes, Havok envelope | DATA deserialization, plane reconstruction and collision conversion |
| Archives (ARC-01/02) | WEST v43 extraction, STF2, browser, source archive diagnostics, verified reuse | Other archive versions and texture layouts; incomplete local archives |
| Database | Selected-resource SQLite store and Blender source inspection | Full catalogue persistence, native conversion from SQLite, broader browser integration |

## Deferred research

- Earlier Kingdom Battle / Sparks of Hope MMB9–12, BVM and legacy animations (LEG-01). Existing research bundles are not integrated; do not advertise support.
- Additional native material, animation, physics and environment consumers once useful samples are available.
- Simultaneous all-LOD import, cloth simulation, game state machines, exact runtime LOD thresholds, meshlet descriptor semantics, complete shader reproduction and map assembly. None is a current character release requirement.

## Validation and evidence

The [v0.49 report](research/local_validation_v049.md) records actual native acceptance with the bounded JSON text fix. [Mesh expansion](research/mesh_loading_gaps_v050.md), [Barbara](research/barbara_mesh_v050.md), [multicolor/float layouts](research/mesh_color_float_v0501.md) and [Rayman 11](research/rayman11_validation.md) distinguish isolated reader evidence from complete production imports. The 569 header and 3,925 primary-record audits are not a count of fully imported models. 43 complete model samples have been studied across the original and additional corpora. The latest entire checkout has not been comprehensively validated.

Keep tests lightweight: use existing pure-Python tests for software invariants and targeted regressions, native smoke/real sample checks for changed import paths, and short reproducible reports. Synthetic fixtures do not establish support for actual game formats. Do not add assets to Git or require exhaustive per-commit native gates. No CI is currently configured.
