"""Native hub Action acceptance against independent source affine skinning.

Usage: blender -b --python-exit-code 1 --python tests/blender_hub_batch_gate.py -- extracted-fixture-directory
"""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action,rig_controls
from io_snowdrop.anim_container import parse,inspect_binding
from io_snowdrop.acl5 import open_clip,local_matrix
from io_snowdrop.coordinates import axis_matrix
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import rows
from io_snowdrop.animation_hierarchy import animation_hierarchy
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
paths=[root/'chr_rayman_01_rig_realtime.mmb',root/'chr_rayman_01_rig_realtime_hair.mmb']
source={}
for p in paths:
    bs,_,meshes=decode(p.read_bytes(),lod_mode='logical')
    for m in meshes:
        pos=np.column_stack((np.array(m.positions),np.ones(len(m.positions))))
        groups={}
        for j,ws in enumerate(m.weights):
            for i,w in ws:
                if w:groups.setdefault(i,[]).append((j,w))
        grouped={}
        for i,pairs in groups.items():
            ids=np.array([p[0] for p in pairs]);weights=np.array([p[1] for p in pairs]);grouped[i]=(ids,weights)
        source[str(p),m.name]=(bs,m,pos,grouped)
base=next(iter(source.values()))[0]
clips=[(p,parse(p.read_bytes())) for p in sorted(root.glob('chr_rayman_p_hub_*.anim'))]
assert len(clips)==19,len(clips)
for alt in ((True,) if "--alternate-only" in sys.argv else (False,True)):
    selected=[(p,c) for p,c in clips if (not inspect_binding(c,base).compatible)==alt]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col,rig,w=import_models(bpy.context,paths,morphs=False,rig_mode='affine',auto_materials=False,use_legacy_preview=False,compatible_skeletons=True,hierarchy_animation=str(selected[0][0]) if alt else '')
    assert not any(o.data.shape_keys for o in col.objects if o.type=='MESH')
    _,_,_,raw=rig_controls(rig)
    axis=np.asarray(axis_matrix(raw));objects=[]
    for o in col.objects:
        if o.type=='MESH':
            bs,m,pos,grouped=source[o['source_path'],o['source_mesh']]
            ids=np.array([a.value for a in o.data.attributes['snowdrop_source_point'].data]);objects.append((o,bs,m,pos,grouped,ids))
    for p,c in selected:
        a=open_clip(c);action=import_action(bpy.context,rig,p)
        target=animation_hierarchy(base,c)[0] if alt else base
        binding={name:i for i,name in enumerate(c.names)}
        names={b.name:i for i,b in enumerate(target)}
        worst=0;count=0
        for f in sorted({0,c.frames//2,c.frames-1}):
            t=1+f*bpy.context.scene.render.fps/bpy.context.scene.render.fps_base/c.rate
            bpy.context.scene.frame_set(math.floor(t),subframe=t-math.floor(t));bpy.context.view_layer.update()
            samples=a.sample(f);g=[]
            for b in target:
                l=np.asarray(local_matrix(*samples[binding[b.name]])) if b.name in binding else np.asarray(rows(b.matrix))
                g.append(l if b.parent<0 else g[b.parent]@l)
            dg=bpy.context.evaluated_depsgraph_get()
            for o,bs,m,pos,grouped,ids in objects:
                want=np.zeros((len(pos),3)) if m.palette else pos[:,:3].copy()
                for raw_bind,i in m.palette:
                    if i not in grouped:continue
                    ix,weight=grouped[i];mat=g[names[bs[i].name]]@np.asarray(rows(raw_bind))
                    want[ix]+=(pos[ix]@mat.T)[:,:3]*weight[:,None]
                want=want@axis.T
                ev=o.evaluated_get(dg);mesh=ev.to_mesh()
                try:
                    got=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',got)
                    e=float(np.max(np.linalg.norm(got.reshape(-1,3)-want[ids],axis=1)));worst=max(worst,e);count+=len(ids)
                finally:ev.to_mesh_clear()
        print('HUB PASS',p.stem,c.frames,count,worst,flush=True);assert worst<1e-4,(p,worst)
        rig.animation_data.action=None;bpy.data.actions.remove(action)
