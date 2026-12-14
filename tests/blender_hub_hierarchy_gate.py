import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action,rig_controls
from io_snowdrop.anim_container import parse
from io_snowdrop.acl5 import open_clip,local_matrix
from io_snowdrop.coordinates import axis_matrix
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import skin_positions
root=Path(sys.argv[sys.argv.index('--')+1])
paths=[root/'chr_rayman_01_rig_realtime.mmb',root/'chr_rayman_01_rig_realtime_hair.mmb']
clip_path=root/'chr_rayman_p_hub_nrm_acting_coop_near_outro_01.anim'
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,morphs=True,rig_mode='affine',auto_materials=False,use_legacy_preview=False,compatible_skeletons=True,hierarchy_animation=str(clip_path))
controls,bones,rests,raw=rig_controls(rig)
assert len(json.loads(rig['source_animation_hierarchy'])['changed_parents'])==5
keys=[k for o in col.objects if o.type=='MESH' and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]]
assert len(keys)==42 and all(k.value==0 for k in keys)
print('MORPH OPT IN',len(keys),'all zero',flush=True)
clip=parse(clip_path.read_bytes());acl=open_clip(clip)
action=import_action(bpy.context,rig,clip_path)
axis=np.eye(4);axis[:3,:3]=axis_matrix(raw)
names={n:i for i,n in enumerate(clip.names)}
source={}
for p in paths:
    bs,_,meshes=decode(p.read_bytes(),lod_mode='logical')
    for m in meshes:source[str(p),m.name]=(bs,m)
objects=[o for o in col.objects if o.type=='MESH']
for f in (0,clip.frames//2,clip.frames-1):
    t=1+f*bpy.context.scene.render.fps/clip.rate;bpy.context.scene.frame_set(math.floor(t),subframe=t-math.floor(t))
    bpy.context.view_layer.update()
    g=[]
    for i,s in enumerate(acl.sample(f)):
        l=np.array(local_matrix(*s));p=clip.parents[i];g.append(l if p<0 else g[p]@l)
    err=max(float(np.max(np.abs(np.array(rig.pose.bones[b.name].matrix)-axis@g[names[b['source_name']]]@axis.T))) for b in controls)
    print('HUB CONTROL',f,err,flush=True);assert err<1e-4
    worst=0.;count=0
    dg=bpy.context.evaluated_depsgraph_get()
    for obj in objects:
        bs,m=source[obj['source_path'],obj['source_mesh']]
        gs=[g[names[b.name]].tolist() for b in bs]
        want=np.array(skin_positions(m,gs))@axis[:3,:3].T
        ids=np.array([a.value for a in obj.data.attributes['snowdrop_source_point'].data])
        ev=obj.evaluated_get(dg);mesh=ev.to_mesh()
        try:
            got=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',got)
            e=float(np.max(np.linalg.norm(got.reshape(-1,3)-want[ids],axis=1)));worst=max(worst,e);count+=len(ids)
        finally:ev.to_mesh_clear()
    print('HUB VERTICES',f,count,worst,flush=True);assert worst<1e-4
# Opt out: ordinary rig and no shape key objects
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,_=import_models(bpy.context,paths,morphs=False,rig_mode='affine',auto_materials=False,use_legacy_preview=False,compatible_skeletons=True)
assert not any(o.data.shape_keys for o in col.objects if o.type=='MESH')
print('MORPH OPT OUT PASS',flush=True)
