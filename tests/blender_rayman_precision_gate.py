"""Forced fallback on real Rayman body/hair and portal Action; both axis modes."""

import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from unittest.mock import patch
import io_snowdrop.blender as importer
from io_snowdrop.mmb24 import decode,FormatError
from io_snowdrop.blender_action import import_action,rig_controls
from io_snowdrop.anim_container import parse
from io_snowdrop.acl5 import open_clip,local_matrix
from io_snowdrop.rig import rows,source_globals
from io_snowdrop.coordinates import axis_matrix
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
paths=[root/'chr_rayman_01_rig_realtime.mmb',root/'chr_rayman_01_rig_realtime_hair.mmb']
clip_path=root/'chr_rayman_p_hub_nrm_portal_enter_01.anim'
source={}
for p in paths:
 bs,aux,ms=decode(p.read_bytes(),lod_mode='logical')
 for m in ms:
  pos=np.column_stack((np.asarray(m.positions),np.ones(len(m.positions))))
  by={}
  for j,ws in enumerate(m.weights):
   for i,w in ws:
    if w:by.setdefault(i,[]).append((j,w))
  grouped={i:(np.array([v for v,_ in pairs]),np.array([w for _,w in pairs])) for i,pairs in by.items()}
  source[str(p),m.name]=(bs,m,pos,grouped)
for raw in (False,True):
 bpy.ops.wm.read_factory_settings(use_empty=True)
 real=importer.initialize_affine_pose
 calls=[0]
 def force(*args):
  calls[0]+=1
  if calls[0]==1:raise FormatError('forced precision path acceptance')
  return real(*args)
 with patch.object(importer,'initialize_affine_pose',side_effect=force):
  col,rig,_=importer.import_models(bpy.context,paths,morphs=False,raw_axes=raw,rig_mode='affine',compatible_skeletons=True,auto_materials=False)
 assert json.loads(rig['snowdrop_rig_precision'])['precision_retry']
 clip=parse(clip_path.read_bytes());acl=open_clip(clip);mapping={n:i for i,n in enumerate(clip.names)}
 axis=np.array(axis_matrix(raw));objects=[o for o in col.objects if o.type=='MESH']
 def gate(f):
  bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
  sample=acl.sample(f) if f is not None else None
  worst=0.;count=0
  for o in objects:
   bs,m,pos,groups=source[o['source_path'],o['source_mesh']]
   local=[local_matrix(*sample[mapping[b.name]]) if sample is not None and b.name in mapping else rows(b.matrix) for b in bs]
   globals_=source_globals(bs,local)
   want=np.zeros((len(pos),3)) if m.palette else pos[:,:3].copy()
   for ib,i in m.palette:
    if i not in groups:continue
    ix,w=groups[i];mat=np.array(globals_[i])@np.array(rows(ib));want[ix]+=((pos[ix]@mat.T)[:,:3])*w[:,None]
   ids=np.array([a.value for a in o.data.attributes['snowdrop_source_point'].data])
   ev=o.evaluated_get(dg);mesh=ev.to_mesh()
   try:
    got=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',got)
    err=float(np.max(np.linalg.norm(got.reshape(-1,3)-(want@axis.T)[ids],axis=1)));worst=max(worst,err);count+=len(ids)
   finally:ev.to_mesh_clear()
  print('RAYMAN PRECISION',raw,f,count,worst,flush=True)
  assert worst<1e-4
 gate(None)
 action=import_action(bpy.context,rig,clip_path)
 for f in sorted({0,clip.frames//2,clip.frames-1}):
  frame=1+f*bpy.context.scene.render.fps/bpy.context.scene.render.fps_base/clip.rate
  bpy.context.scene.frame_set(math.floor(frame),subframe=frame-math.floor(frame));gate(f)
