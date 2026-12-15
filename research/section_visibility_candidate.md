# Section visibility provenance and manual preview (candidate)

## Original source corpus, 2026-12-15

Scope: original WEST index and archive parts 14, 15, 16, 60, 61, 62, 75.
Select character graph objects, steambot character compounds and all skn_
gear definitions by the indexed resource paths. 611 definitions, 590
decoded, 21 unavailable (18 require part 1000, one 1001, two 1003).
Zero decode/inspection failures. 3434 explicit MMB MeshSkinned targets,
all have exactly one incoming pin-0 connection; none have a direct field
whose name contains visibility or enable. No MeshStatic/Mesh targets in
this scoped sample. These are graph target occurrences, not unique models.

Direct pin-0 producers include 870 reroutes, 698 bool constants and 435
Comparison/And operations. The new bounded trace follows uniquely
connected Reroute output 0 / input 128, retaining node and pin identities.
After following reroutes: 698 raw bool literals (694 Special(1), four
Special(2)), 1271 explicitly named declared inputs, 1453 other expressions,
12 exact skeleton-prop output links. No ambiguous/cyclic/missing routes in
this corpus. Names include Visible (666), Visibile (384), Visibility (75),
Armor Visibility, weapon, limb, stilt and hat controls. These names are
not global identities; preserve the graph, nested path and node/pin.

## Recovered native skeleton prop compound

steambot/nodes/compounds/character_prop_visibility_by_skeleton.mcompoundnode
is a 948-byte decoded resource in part 14, SHA256
10efb9a432ec8498439f30006a7e33982f04570e02ed5ecad354af809faf1c9e.
Input declarations: 101 Allow Visible, 103 Bone Name, 104 Skeleton.
Default graph contains typed bool Special(1) to pin 101 and empty string
to 103. Output declaration Visibility; instances use source pin 16283.
Actual root graph nodes/links:
- Bone selector by name 3411 receives Skeleton and Bone Name; output 2
  feeds selector 3410 input 1, which also receives Skeleton.
- Selector output 2 feeds Matrix44ToTransRotScale 3380 input 3.
- Decomposition output 2 feeds Vector/Split3 3381 input 3.
- Split output 0 feeds Comparison/Greater 3382 input 101.
- Typed float constant 3384 passes through Conversion/Implicit 3383 to
  Greater input 102.
- Greater output 16283 feeds Comparison/And 3379 input 2; Allow Visible
  feeds its input 1; AND output 0 feeds the compound output.

This establishes a plausible bone scale component gate combined with
Allow Visible. Exact matrix-space semantics, split/decomposition pin
interpretation and engine arithmetic are not yet independently proven.
Threshold raw tagged word 0x37333335: legacy scalar view 1.0681153071345761e-5,
compact scalar candidate 0.10000000149011612. Keep the candidate and
source word separate; do not infer a production threshold. The raw bool
tokens have not been mapped to true/false by this work.

14 named instances occur in 11 decoded graphs. 12 direct/recognized
mesh routes: seven rope (def_rope_0), two kite (def_kite_0), one fishing
rod (def_fishingRod_0), two ball (def_ball_0). Other instances feed further
expressions, including a reroute in general Teensie visuals and a conversion
in two soldier worldmap definitions. Those are not automatically evaluated.
The prior Kingdom Battle symbol report distinguishes skeletal Type and
InheritScale but does not prove this modern runtime evaluator. No fresh
legacy binary trace was done here.

## Implementation

Retain visibility fields, raw scalar atoms, upstream node identity and
bounded candidate routes. Preserve named inputs, raw bool tokens, and
the skeleton prop's Allow Visible, Bone Name and Skeleton source links.
All unresolved expressions remain explicit. Match exact model/mesh
identities in selected graph scope; preserve aliases of deduplicated
sections and report incomplete graph evidence separately from missing
targets. Conflicting literal tokens are review candidates, not guessed
defaults. Explicit native graph overrides bypass archive-plan evidence.
Object Properties > Snowdrop Mesh Sections provides independent manual
view-layer and render hide controls and source-route evidence. No automatic
visibility changes. Deduplicated objects still share manual visibility
across their contributing source aliases.

## Acceptance

Seven focused standalone tests in tests/test_visibility_routes.py passed
locally; the original corpus census tests/corpus_section_visibility.py
ran successfully with the counts above. Additional section evidence
tests and extended original-archive Blender gate are written but not yet
run. Blender tarball restored in this session was truncated (307727344
bytes on disk versus 377826816 recorded in the Library); tar/xz reported
unexpected EOF. No native UI/import or full historic suite acceptance
claimed. Draft only until native validation succeeds.

Next: resolve typed boolean atoms from independent source/symbol
evidence, trace the parent graph input/default and expression routes
without evaluating unknown operations, then implement narrowly verified
runtime-equivalent visibility where the exact contract is known.
