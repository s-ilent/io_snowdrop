import sys,json
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from io_snowdrop.blender import import_models
bpy.ops.wm.read_factory_settings(use_empty=True)
fixture=Path(sys.argv[sys.argv.index('--')+1])
paths=sorted((fixture/'steambot/baked/art/characters/chr_rayman_01/rig').glob('*.mmb'))
col,rig,warnings=import_models(bpy.context,paths,rig_mode='affine',compatible_skeletons=True)
summary=json.loads(col['source_material_summary'])
print('SUMMARY',len(summary),sum(bool(x['image_roles']) for x in summary),flush=True)
print('WARNINGS',json.dumps(warnings),flush=True)
assert len(summary)==10 and all(x['image_roles'] for x in summary)
hair=[];sheen=[]
for obj in col.objects:
 if obj.type!='MESH':continue
 for m in obj.data.materials:
  s=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
  if 'snowdrop_hair_reflection_preview' in m:
   assert s.inputs['Roughness'].is_linked and s.inputs['IOR'].is_linked
   assert m.get('snowdrop_hair_histogram_bias')==-1.,m.name
   hair.append(m.name)
  if 'snowdrop_sheen_preview' in m:
   assert s.inputs['Base Color'].is_linked
   sheen.append(m.name)
print('HAIR',hair,'SHEEN',sheen,flush=True)
assert len(hair)>=3 and sheen
print('NATIVE IMPORT PASS',flush=True)
