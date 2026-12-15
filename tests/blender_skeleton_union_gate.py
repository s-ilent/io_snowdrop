"""Original-model skeleton-union acceptance; independent per-file skinning.

Usage: blender -b -t 2 --python-exit-code 1 --python tests/blender_skeleton_union_gate.py -- <fixture-dir> <skeleton|seabreather> [--reverse] [--raw-axes] [--compensate-scale]
"""
import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action,rig_controls
from io_snowdrop.mmb24 import decode,FormatError
from io_snowdrop.rig import rows
from io_snowdrop.affine_rig import compose_pose
from io_snowdrop.coordinates import axis_matrix
from io_snowdrop.anim_container import parse,inspect_binding
from io_snowdrop.acl5 import open_clip,local_matrix
args=sys.argv[sys.argv.index('--')+1:]
root=Path(args[0]).resolve();case=args[1];flags=set(args[2:])
raw='--raw-axes' in flags;comp='--compensate-scale' in flags
paths=sorted(p for p in root.glob(f'chr_{case}*.mmb') if 'highpoly' not in p.name)
assert len(paths)==3
if '--reverse' in flags:paths.reverse()
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,morphs=False,raw_axes=raw,rig_mode='affine_compensated' if comp else 'affine',compatible_skeletons=True,deduplicate=False,auto_materials=False,use_legacy_preview=False)
report=json.loads(col['source_skeleton_merge'])
count={'skeleton':94,'seabreather':68}[case]
assert report['mode']=='union' and rig['source_control_count']==count,report
assert len([o for o in col.objects if o.type=='ARMATURE'])==1
source={}
for p in paths:
    bs,_,meshes=decode(p.read_bytes(),lod_mode='logical')
    for m in meshes:
        pos=np.column_stack((np.asarray(m.positions),np.ones(len(m.positions))))
        by={}
        for j,ws in enumerate(m.weights):
            for i,w in ws:
                if w:by.setdefault(i,[]).append((j,w))
        grouped={i:(np.array([v for v,_ in pairs]),np.array([w for _,w in pairs])) for i,pairs in by.items()}
        source[str(p),m.name]=(bs,m,pos,grouped)
axis=np.asarray(axis_matrix(raw));objects=[]
for o in col.objects:
    if o.type=='MESH':
        bs,m,pos,groups=source[o['source_path'],o['source_mesh']]
        if m.palette:assert o.parent==rig and sum(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)==1
        ids=np.array([a.value for a in o.data.attributes['snowdrop_source_point'].data])
        objects.append((o,bs,m,pos,groups,ids))
def check(clip=None,acl=None,sample=None):
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    worst=0.;n=0
    lookup={name:i for i,name in enumerate(clip.names)} if clip else {}
    values=acl.sample(sample) if clip else None
    for o,bs,m,pos,groups,ids in objects:
        g=[]
        for b in bs:
            l=np.asarray(local_matrix(*values[lookup[b.name]]) if b.name in lookup else rows(b.matrix))
            g.append(l if b.parent<0 else compose_pose(g[b.parent],l,comp))
        want=np.zeros((len(pos),3)) if m.palette else pos[:,:3].copy()
        for raw_bind,i in m.palette:
            if i not in groups:continue
            ix,w=groups[i];mat=g[i]@np.asarray(rows(raw_bind))
            want[ix]+=(pos[ix]@mat.T)[:,:3]*w[:,None]
        ev=o.evaluated_get(dg);mesh=ev.to_mesh()
        try:
            got=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',got)
            worst=max(worst,float(np.max(np.linalg.norm(got.reshape(-1,3)-(want@axis.T)[ids],axis=1))));n+=len(ids)
        finally:ev.to_mesh_clear()
    assert n>0 and worst<1e-4,(sample,n,worst)
    return n,worst
print('UNION',case,sorted(flags),count,len(report['added_bones']),len(objects),'REST',check(),flush=True)
_,bones,_,_=rig_controls(rig)
for p in sorted(root.glob(f'*{case}*.anim')):
    clip=parse(p.read_bytes())
    if not inspect_binding(clip,bones).compatible:
        print('REJECT EXPECTED',p.name,flush=True);continue
    try:acl=open_clip(clip)
    except FormatError as exc:
        print('UNSUPPORTED SAMPLE CODEC',p.name,str(exc),flush=True);continue
    action=import_action(bpy.context,rig,p)
    n=0;worst=0.
    for sample in sorted({0,clip.frames//2,clip.frames-1}):
        frame=1+sample*bpy.context.scene.render.fps/bpy.context.scene.render.fps_base/clip.rate
        bpy.context.scene.frame_set(math.floor(frame),subframe=frame-math.floor(frame))
        cnt,error=check(clip,acl,sample);n+=cnt;worst=max(worst,error)
    print('ACTION PASS',p.name,clip.frames,n,worst,flush=True)
print('COMPLETE',case,sorted(flags),flush=True)
