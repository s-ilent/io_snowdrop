import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[sys.argv.index('--')+1])
from io_snowdrop.blender import import_models
import bpy
root=Path(sys.argv[sys.argv.index('--')+2]);case=sys.argv[sys.argv.index('--')+3]
base=root/'steambot/baked/art/characters'
for name,files in {
 'classic':('chr_rayman_11',['chr_her_rayman_11_rig.mmb']),
 'shop':('chr_rayman_11',['chr_her_rayman_11_costumeshop_rig.mmb']),
 'murphy':('chr_murphy_01',['chr_murphy_01_rig_realtime.mmb']),
 'rayman':('chr_rayman_01',['chr_rayman_01_rig_realtime.mmb','chr_rayman_01_rig_realtime_hair.mmb'])
}.items():
 if case not in (name,'all'):continue
 bpy.ops.wm.read_factory_settings(use_empty=True)
 folder,mm=files;paths=[base/folder/'rig'/f for f in mm]
 col,rig,warnings=import_models(bpy.context,paths,rig_mode='affine',compatible_skeletons=True)
 summary=json.loads(col['source_material_summary'])
 print('MATERIALS',name,json.dumps(summary),flush=True)
 print('WARNINGS',name,json.dumps(warnings),flush=True)
 assert all(x['kind']=='native' for x in summary),summary
 assert all(x['image_roles'] for x in summary),summary
 assert 'snowdrop_auto_material_source_text' in col
 # all classic and murphy sections must have linked base color
 if name!='rayman':
  for obj in col.objects:
   if obj.type=='MESH':
    for mat in obj.data.materials:
     shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
     assert shader.inputs['Base Color'].is_linked,mat.name
 print('PASS',name,flush=True)
