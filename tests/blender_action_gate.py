"""Blender 4.5: blender -b --python-exit-code 1 --python tests/blender_action_gate.py -- clip.anim body.mmb [hair.mmb ...]."""
import sys
from pathlib import Path
import math
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from mathutils import Matrix,Vector
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action
from io_snowdrop.anim_container import parse
from io_snowdrop.acl5 import open_clip,bound_locals
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import rows,source_globals,skin_positions

args=sys.argv[sys.argv.index('--')+1:]
compensated='--compensate-scale' in args
if compensated:args.remove('--compensate-scale')
assert len(args)>=2
clip_path=Path(args[0]);paths=[Path(p) for p in args[1:]]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps=24;bpy.context.scene.render.fps_base=1
col,rig,_=import_models(bpy.context,paths,rig_mode='affine_compensated' if compensated else 'affine')
assert rig['source_scale_inheritance']==('NONE' if compensated else 'FULL')
assert all(b.inherit_scale==('NONE' if compensated and b.get('source_control',False) else 'FULL') for b in rig.data.bones)
clip=parse(clip_path.read_bytes());acl=open_clip(clip)
action=import_action(bpy.context,rig,clip_path)
import json,base64
source=json.loads(bpy.data.texts[action['snowdrop_source_animation_text']].as_string())
assert source['status'] in ('acl_decoded','raw_banks_decoded') and base64.b64decode(source['raw_base64'])==clip_path.read_bytes()
sources={}
for p in paths:
    bones,_,meshes=decode(p.read_bytes())
    for m in meshes:sources[str(p),m.name]=(bones,m)
axis=Matrix(((-1,0,0),(0,0,-1),(0,1,0)))
def expected_globals(bones,locals_):
    if not compensated:return source_globals(bones,locals_)
    result=[]
    for bone,local in zip(bones,locals_):
        local=np.array(local)
        if bone.parent<0:result.append(local);continue
        parent=result[bone.parent];g=parent@local
        axes=parent[:3,:3];length=np.linalg.norm(axes,axis=0)
        assert min(length)>1e-12
        g[:3,:3]=(axes/length)@local[:3,:3]
        result.append(g)
    return result

for i in sorted({0,acl.frames//2,acl.frames-1,min(113,acl.frames-1)}):
    f=1+i*24/acl.rate
    bpy.context.scene.frame_set(math.floor(f),subframe=f-math.floor(f))
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    count=0;worst=0.
    for obj in col.objects:
        if obj.type!='MESH':continue
        bones,m=sources[obj['source_path'],obj['source_mesh']]
        locals_=bound_locals(clip,acl,i,bones,[rows(b.matrix) for b in bones])
        expected=skin_positions(m,expected_globals(bones,locals_))
        evaluated=obj.evaluated_get(dg);mesh=evaluated.to_mesh()
        try:
            ids=[r.value for r in obj.data.attributes['snowdrop_source_point'].data]
            assert obj['source_vertex_count']==len(expected) and len(mesh.vertices)==len(ids)
            for v,p in zip(mesh.vertices,(expected[i] for i in ids)):
                worst=max(worst,(v.co-axis@Vector(p)).length);count+=1
        finally:evaluated.to_mesh_clear()
    assert count>0 and worst<1e-4,(i,count,worst)
    print('ACTION GATE PASS',i,count,'vertices; max error',worst)
