"""Native rig-only Betilla gate using original chunk-0 MMB headers and total sizes.
No geometry payload is required. Tests real palettes, not actual vertices.
"""

import sys,json,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Matrix, Vector
from types import SimpleNamespace
from io_snowdrop.mmb24 import headers
from io_snowdrop.affine_rig import build_plan,evaluate
from io_snowdrop.rig import names_for
from io_snowdrop.coordinates import axis_matrix
from io_snowdrop.skeleton_merge import merge_compatible
from io_snowdrop.mmb24 import Mesh
args=sys.argv[sys.argv.index('--')+1:]
assert len(args)==4,'provide body header, declared body size, hair header, declared hair size'
data=[(args[i],int(args[i+1])) for i in (0,2)]
decoded=[]
for path,size in data:
 bs,aux,hs=headers(Path(path).read_bytes(),declared_size=size)
 # Use all original palettes; weights not needed for control-only probe.
 ms=[Mesh(h['name'],[],[],[],[],[],[],[],h['palette'],{}, {}) for h in hs]
 decoded.append((Path(path),bs,aux,ms))
for group in (decoded[:1],decoded[1:],decoded):
 try: bs,dd,aux,report=merge_compatible(group,allow_unused_pose_differences=True)
 except Exception as e: raise RuntimeError('Betilla headers are not compatible') from e
 for comp in (False,True):
  for raw in (False,True):
   from io_snowdrop.blender_rig_precision import create_edit_bones, initialize_affine_pose
   from io_snowdrop.mmb24 import FormatError
   basis=Matrix(axis_matrix(raw)).to_4x4()
   bpy.ops.wm.read_factory_settings(use_empty=True)
   arm=bpy.data.armatures.new('test');rig=bpy.data.objects.new('test',arm);bpy.context.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True)
   for precise in (False,True):
    nodes,maps,globals_=build_plan(bs,[m for _,_,_,ms in dd for m in ms],names_for(bs),compensate_scale=comp,precision_frames=precise)
    expected,skin=evaluate(nodes)
    mats=[basis@Matrix(n.rest.tolist())@basis.inverted() for n in nodes]
    create_edit_bones(rig,[n.name for n in nodes],mats,[n.parent for n in nodes])
    try:
     report=initialize_affine_pose(bpy.context,rig,nodes,mats,basis,expected)
    except FormatError as exc:
     print('BETILLA INITIAL FAIL',len(group),comp,raw,str(exc),flush=True)
     if precise:raise
     continue
    print('BETILLA PASS',len(group),group[0][0].name,comp,raw,len(nodes),precise,report,flush=True)
    break
