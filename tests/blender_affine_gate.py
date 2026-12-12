"""Run inside Blender 4.5+: blender -b -t 1 --python-exit-code 1 --python tests/blender_affine_gate.py -- model.mmb [hair.mmb ...]."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from mathutils import Matrix,Vector
from io_snowdrop.blender import import_models
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import source_globals,skin_positions,names_for,shared_skeleton
from io_snowdrop.affine_rig import build_plan
import numpy as np

args=sys.argv[sys.argv.index('--')+1:]
raw_axes='--raw-axes' in args
compensated='--compensate-scale' in args
paths=[Path(p) for p in args if p not in ('--raw-axes','--compensate-scale')]
assert paths,'supply at least one MMB'
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,_=import_models(bpy.context,paths,raw_axes=raw_axes,rig_mode='affine_compensated' if compensated else 'affine')
source={};decoded=[]
for p in paths:
    bones,aux,meshes=decode(p.read_bytes(),lod_mode='logical')
    decoded.append((p,bones,aux,meshes))
    if compensated:
        from io_snowdrop.affine_rig import compose_pose,matrix
        g=[]
        for bone in bones:
            local=matrix(bone.matrix)
            g.append(local if bone.parent<0 else compose_pose(g[bone.parent],local,True))
    else:g=source_globals(bones)
    for m in meshes:source[str(p),m.name]=m,g
axis=Matrix.Identity(3) if raw_axes else Matrix(((-1,0,0),(0,0,-1),(0,1,0)))
bones=shared_skeleton(decoded)
nodes,_,_=build_plan(bones,[m for _,_,_,ms in decoded for m in ms],names_for(bones),compensate_scale=compensated)
basis=axis.to_4x4();errors=[]
for n in nodes:
    expected=basis@Matrix(n.rest.tolist())@basis.inverted()
    actual=rig.data.bones[n.name].matrix_local
    errors.append(max(abs(actual[i][j]-expected[i][j]) for i in range(4) for j in range(4)))
assert max(errors)<1e-4 and np.quantile(errors,.99)<2e-5,(max(errors),np.quantile(errors,.99))
print('REST FIDELITY PASS',max(errors),np.quantile(errors,.99))
def check(offset):
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    count=0;worst=0.
    for obj in col.objects:
        if obj.type!='MESH':continue
        m,g=source[obj['source_path'],obj['source_mesh']]
        expected=skin_positions(m,g)
        evaluated=obj.evaluated_get(dg);mesh=evaluated.to_mesh()
        try:
            ids=[r.value for r in obj.data.attributes['snowdrop_source_point'].data]
            assert obj['source_vertex_count']==len(expected) and len(mesh.vertices)==len(ids)
            for v,p in zip(mesh.vertices,(expected[i] for i in ids)):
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
