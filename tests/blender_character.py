"""Real-asset gate. Run Blender headlessly with -- body.mmb hair.mmb [texture_dir]."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from io_snowdrop.blender import import_models
from io_snowdrop.mmb24 import decode
import json

args=sys.argv[sys.argv.index('--')+1:]
assert len(args) in (2,3), 'pass body.mmb hair.mmb [texture_dir] after --'
paths=[Path(x) for x in args[:2]]
col,rig,warnings=import_models(bpy.context,paths,textures=args[2] if len(args)==3 else '')
objs=[o for o in col.objects if o.type=='MESH']; expected={(str(p),m.name):m for p in paths for m in decode(p.read_bytes())[2]}
assert len(objs)==10 and len(expected)==12
assert {(p,o['source_mesh']) for o in objs for p in json.loads(o['source_paths'])}==set(expected)
assert len(rig.data.bones)==250

def evaluated(obj):
    bpy.context.view_layer.update();e=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh()
    try:return [v.co.copy() for v in mesh.vertices]
    finally:e.to_mesh_clear()

max_rest=max_morph=0.;shape_count=0
for obj in objs:
    src=expected[(obj['source_path'],obj['source_mesh'])]
    assert len(obj.data.vertices)==len(src.positions) and len(obj.data.polygons)==len(src.triangles)
    assert obj.modifiers[0].object==rig
    assert len(obj.data.materials)==1
    base=evaluated(obj)
    max_rest=max(max_rest,max((a-v.co).length for a,v in zip(base,obj.data.vertices)))
    if src.morphs:
        keys=obj.data.shape_keys.key_blocks; assert len(keys)==len(src.morphs)+1;shape_count+=len(src.morphs)
        for name,deltas in src.morphs.items():
            keys[name].value=1;posed=evaluated(obj)
            max_morph=max(max_morph,max((b-a-Vector((d[0],-d[2],d[1]))).length for a,b,d in zip(base,posed,deltas)))
            keys[name].value=0
assert shape_count==42
assert max_rest<1e-4 and max_morph<1e-4,(max_rest,max_morph)
# Find a weighted leaf bone and verify its linear blend contribution.
leaf=next(b for b in rig.data.bones if not b.children and any(b.name in o.vertex_groups for o in objs))
obj=next(o for o in objs if leaf.name in o.vertex_groups);group=obj.vertex_groups[leaf.name]
base=evaluated(obj);delta=Vector((.02,0,0));world_delta=leaf.matrix_local.to_3x3()@delta
rig.pose.bones[leaf.name].location=delta
posed=evaluated(obj);max_pose=max((b-a-world_delta*next((g.weight for g in v.groups if g.group==group.index),0.)).length for a,b,v in zip(base,posed,obj.data.vertices))
assert max_pose<1e-4,max_pose
print(f'Snowdrop real character gate PASS: {len(objs)} meshes, {shape_count} morphs, rest={max_rest:.3g}, morph={max_morph:.3g}, pose={max_pose:.3g}, material warnings={len(warnings)}')
