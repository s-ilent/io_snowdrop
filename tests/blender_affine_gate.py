"""Run inside Blender 4.5+: blender -b -t 1 --python-exit-code 1 --python tests/blender_affine_gate.py -- model.mmb [hair.mmb ...]."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from mathutils import Matrix,Vector
from io_snowdrop.blender import import_models
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import source_globals,skin_positions

paths=[Path(p) for p in sys.argv[sys.argv.index('--')+1:]]
assert paths,'supply at least one MMB'
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,_=import_models(bpy.context,paths,rig_mode='affine')
source={}
for p in paths:
    bones,_,meshes=decode(p.read_bytes())
    for m in meshes:source[str(p),m.name]=m,source_globals(bones)
axis=Matrix(((1,0,0),(0,0,-1),(0,1,0)))
def check(offset):
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    count=0;worst=0.
    for obj in col.objects:
        if obj.type!='MESH':continue
        m,g=source[obj['source_path'],obj['source_mesh']]
        expected=skin_positions(m,g)
        evaluated=obj.evaluated_get(dg);mesh=evaluated.to_mesh()
        try:
            assert len(mesh.vertices)==len(expected)
            for v,p in zip(mesh.vertices,expected):
                worst=max(worst,(v.co-(axis@Vector(p)+offset)).length);count+=1
        finally:evaluated.to_mesh_clear()
    assert count>0 and worst<1e-4,(count,worst)
    print('AFFINE GATE PASS',count,'vertices; max error',worst)
check(Vector((0,0,0)))
# Translate every source root by a common armature-space offset. This exercises
# dynamic inheritance, not just the initial stored pose.
shift=Vector((.1,.2,.3))
for pb in rig.pose.bones:
    if pb.parent is None:
        local=pb.bone.matrix_local.to_3x3().inverted()@shift
        pb.location+=local
check(shift)
