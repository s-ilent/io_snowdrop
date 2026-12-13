"""Native assembly gate: body/hair/clothes, both axes and inheritance modes.
Usage: blender -b --python-exit-code 1 --python tests/blender_barbara_assembly_gate.py -- models_dir prize_dance.anim [--standard] [--raw-axes] [--compensate-scale] [--reverse]
Models_dir contains the original extracted MMB basenames.
"""
import sys, json, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action
from io_snowdrop.mmb24 import decode
from io_snowdrop.anim_container import parse
from io_snowdrop.acl5 import open_clip, bound_locals
from io_snowdrop.rig import rows
from io_snowdrop.affine_rig import compose_pose
from io_snowdrop.coordinates import axis_matrix

args=sys.argv[sys.argv.index('--')+1:]
root,clip_path=map(Path,args[:2]); flags=set(args[2:])
standard='--standard' in flags; raw='--raw-axes' in flags; compensated='--compensate-scale' in flags
stem='chr_barbara_01'+('' if standard else '_costumeshop')+'_rig_realtime'
paths=[root/(stem+s+'.mmb') for s in (('','_clothes','_hair') if standard else ('','_hair'))]
if '--reverse' in flags:paths.reverse()
mode='affine_compensated' if compensated else 'affine'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps=24
col,rig,_=import_models(bpy.context,paths,raw_axes=raw,rig_mode=mode,compatible_skeletons=True,
                       deduplicate=False,use_legacy_preview=False)
report=json.loads(col['source_skeleton_merge'])
assert len(report['unused_pose_resolutions'])==(0 if standard else 21),report
assert rig['source_control_count']==(299 if standard else 297)
assert all(Path(r['owner']).stem==stem for r in report['unused_pose_resolutions'])
objects=[o for o in col.objects if o.type=='MESH']
assert len(objects)==(15 if standard else 14)
assert all(o.parent==rig and sum(m.type=='ARMATURE' and m.object==rig for m in o.modifiers)==1 for o in objects)
assert len([o for o in col.objects if o.type=='ARMATURE'])==1
source={}
for p in paths:
    bones,_,meshes=decode(p.read_bytes(),lod_mode='logical')
    for m in meshes:source[str(p),m.name]=(bones,m)
axis=np.asarray(axis_matrix(raw))
clip=parse(clip_path.read_bytes());acl=open_clip(clip)

def expected(bones,m,sample):
    locals_=[rows(b.matrix) for b in bones]
    if sample is not None:locals_=bound_locals(clip,acl,sample,bones,locals_)
    globals_=[]
    for b,l in zip(bones,locals_):
        l=np.asarray(l,dtype=float)
        globals_.append(l if b.parent<0 else compose_pose(globals_[b.parent],l,compensated))
    positions=np.asarray(m.positions);hom=np.column_stack((positions,np.ones(len(positions))))
    out=np.zeros_like(positions)
    # independent per-file source matrices and weights, no canonical merge in oracle
    binds={i:globals_[i]@np.asarray(rows(mat)) for mat,i in m.palette}
    if not binds:return positions@axis.T
    bybone={}
    for v,weights in enumerate(m.weights):
        for i,w in weights:
            if w:bybone.setdefault(i,[]).append((v,w))
    for i,pairs in bybone.items():
        ids=np.array([p[0] for p in pairs]);weights=np.array([p[1] for p in pairs]);out[ids]+=((hom[ids]@binds[i].T)[:,:3])*weights[:,None]
    return out@axis.T

def gate(sample):
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get();count=0;worst=0.
    for o in objects:
        bones,m=source[o['source_path'],o['source_mesh']]
        ids=np.array([r.value for r in o.data.attributes['snowdrop_source_point'].data]);want=expected(bones,m,sample)[ids]
        ev=o.evaluated_get(dg);mesh=ev.to_mesh()
        try:
            a=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',a)
            worst=max(worst,float(np.max(np.linalg.norm(a.reshape(-1,3)-want,axis=1))));count+=len(ids)
        finally:ev.to_mesh_clear()
    assert worst<1e-4,(sample,count,worst)
    print('ASSEMBLY PASS',mode,flags,'sample',sample,'vertices',count,'max error',worst,flush=True)
gate(None)
# Costume shop uses exact clip; standard clothes subset also matches 297 source
# names and standard hair's two extra controls stay at their file-local defaults.
action=import_action(bpy.context,rig,clip_path)
assert action['source_samples']==359
for i in (0,113,179,358):
    f=1+i*24/acl.rate;bpy.context.scene.frame_set(math.floor(f),subframe=f-math.floor(f));gate(i)
