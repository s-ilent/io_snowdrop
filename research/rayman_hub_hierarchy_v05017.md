# Rayman hub hierarchy and shape-key defaults (v0.50.17)

The full standard Rayman body/hair model contains 250 controls. Six available
`chr_rayman_p_hub_nrm_acting_coop_*.anim` clips contain all 250 names but detach
five body branches (head, arms and legs) to the root. Direct binding is
correctly rejected on the standard hierarchy; ordinary TRS channels cannot
generally reproduce the source affine poses by converting these clips back
to the original hierarchy without shear.

An explicit Animation hierarchy override (ANIM) on MMB import accepts a
complete name-identical clip, permitting only detachment to an existing
ancestor and rejecting changes to roots, arbitrary reparenting, non-TRS
reference locals or any change to reference globals. Source model records,
skin palettes, inverse binds, indices and source order are unchanged.
A separate full-inheritance Source pose rig is built, with the changed
parent identities and ANIM hash retained. This is an interim workflow;
ordinary and alternate hierarchy clips still require separate rigs.
Experimental compensated scale and facial drivers are not supported with
the override. The model importer and archive browser review both expose
the override; the latter expects an extracted ANIM path.

Native Blender 4.5.17 batch: all 19 available hub clips imported and baked,
then compared at first, middle and last source sample (33,902 evaluated
vertices each). 13 standard rig clips (2 portal, 11 shop) passed; max
error 3.96124e-6 source units. Six alternate co-op clips passed; max
error 1.26555e-6 source units. Total 1,932,414 vertex-sample comparisons.
One additional indexed hub clip was unavailable. No original-engine
evaluation or visual comparison claimed; user-provided screenshots'
exact filename labels could not be retrieved in this run.

The old default creates 42 nonbasis Rayman shape keys, all at zero weight
in the native reproduction. The two GUI import paths now default to
not creating shape keys. If opted in, use relative keys, explicitly set
each weight to zero and select Basis. Existing imported characters are
unchanged; programmatic import_models keeps its former default for
compatibility. Experimental corrective facial drivers still opt in.
Native tests verify both opt-in and opt-out, with no nonzero keys observed.

Standalone suite: 249 run, 247 pass, two optional backend skips.
See tests/blender_hub_hierarchy_gate.py and tests/blender_hub_batch_gate.py.
No source asset bytes committed. Skeleton union work remains separate.
