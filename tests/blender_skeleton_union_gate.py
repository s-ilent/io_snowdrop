"""Real-asset native union gate. Run with explicitly selected related MMBs.

blender -b --python-exit-code 1 --python tests/blender_skeleton_union_gate.py -- 94 body.mmb moustache.mmb hat.mmb
Repeat for the 68-bone Seabreather union; use --reverse and --raw-axes.
Optional --clip PATH verifies an authored compatible Action on the union.
"""
import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import source_globals,skin_positions,rows
from io_snowdrop.coordinates import axis_matrix
from io_snowdrop.anim_container import parse,inspect_binding
from io_snowdrop.acl5 import open_clip,local_matrix
args=sys.argv[sys.argv.index('--')+1:]
count=int(args.pop(0));clip_path=None
if '--clip' in args:
    i=args.index('--clip');clip_path=Path(args[i+1]);del args[i:i+2]
raw='--raw-axes' in args;reverse='--reverse' in args
paths=[Path(p).resolve() for p in args if p not in ('--raw-axes','--reverse')]
if reverse:paths.reverse()
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,morphs=False,raw_axes=raw,rig_mode='affine',compatible_skeletons=True,deduplicate=False,auto_materials=False,use_legacy_preview=False)
report=json.loads(col['source_skeleton_merge'])
assert report['mode']=='union' and rig['source_control_count']==count
assert len([o for o in col.objects if o.type=='ARMATURE'])==1
source={}
for p in paths:
    bs,_,meshes=decode(p.read_bytes(),lod_mode='logical')
    for m in meshes:source[str(p),m.name]=(bs,m)
axis=np.asarray(axis_matrix(raw))
objects=[o for o in col.objects if o.type=='MESH']
assert all(o.parent==rig and sum(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)==1 for o in objects if source[o['source_path'],o['source_mesh']][1].palette)
def check(sample=None,clip=None,acl=None):
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    worst=0.;n=0
    for o in objects:
        bs,m=source[o['source_path'],o['source_mesh']]
        local=[rows(b.matrix) for b in bs]
        if sample is not None:
            lookup={name:i for i,name in enumerate(clip.names)}
            values=acl.sample(sample)
            local=[local_matrix(*values[lookup[b.name]]) if b.name in lookup else l for b,l in zip(bs,local)]
        want=np.asarray(skin_positions(m,source_globals(bs,local)))@axis.T
        ids=np.array([a.value for a in o.data.attributes['snowdrop_source_point'].data])
        ev=o.evaluated_get(dg);mesh=ev.to_mesh()
        try:
            got=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',got)
            worst=max(worst,float(np.max(np.linalg.norm(got.reshape(-1,3)-want[ids],axis=1))));n+=len(ids)
        finally:ev.to_mesh_clear()
    print('UNION GATE',count,sample,n,worst,flush=True);assert n>0 and worst<1e-4
check()
if clip_path is not None:
    clip=parse(clip_path.read_bytes());acl=open_clip(clip)
    # The Action planner rejects incompatible source parents.
    action=import_action(bpy.context,rig,clip_path)
    for sample in sorted({0,clip.frames//2,clip.frames-1}):
        frame=1+sample*bpy.context.scene.render.fps/bpy.context.scene.render.fps_base/clip.rate
        bpy.context.scene.frame_set(math.floor(frame),subframe=frame-math.floor(frame))
        check(sample,clip,acl)
