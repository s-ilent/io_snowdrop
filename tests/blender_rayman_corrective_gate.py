"""Native corrective filtering and explicit source facial driver acceptance."""

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender import import_models
from io_snowdrop.native_materials import load_facial
from io_snowdrop.bv2 import TaggedInt,TaggedFloat
from copy import deepcopy
for x in (TaggedInt(60,0),TaggedFloat(0x3e000001)):
 y=deepcopy(x);assert y.word==x.word
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
paths=[root/'chr_rayman_01_rig_realtime.mmb',root/'chr_rayman_01_rig_realtime_hair.mmb']
graph=root/'chr_rayman_01_visuals.mcompoundnode'
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,morphs=True,raw_correctives=False,rig_mode='affine',compatible_skeletons=True,auto_materials=False)
shapes=[k for o in col.objects if o.type=='MESH' and o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]]
assert all(k.value==0 and not k.name.casefold().startswith('corr_') for k in shapes)
head=next(o for o in col.objects if o.get('source_mesh')=='msh_head')
omitted=json.loads(head['snowdrop_withheld_correctives'])
assert 'CORR_brows_midcorrugatorFull' in omitted
model_texts=json.loads(col['snowdrop_source_model_texts'])
record=json.loads(bpy.data.texts[model_texts[0]['text']].as_string())
head_source=next(x['mesh'] for x in record['sections'] if x.get('mesh',{}).get('name')=='msh_head')
assert len(head_source['morphs']['CORR_brows_midcorrugatorFull'])==4140
print('SAFE MORPHS',len(shapes),len(omitted),rig['snowdrop_rig_precision'],flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,morphs=True,raw_correctives=False,rig_mode='affine',compatible_skeletons=True,native_graph=str(graph),native_facial=True,auto_materials=False)
head=next(o for o in col.objects if o.get('source_mesh')=='msh_head')
print('DRIVER COUNT',col['source_facial_driver_count'],flush=True)
assert col['source_facial_driver_count']==42
central=head.data.shape_keys.key_blocks['CORR_brows_midcorrugatorFull']
assert abs(central.value)<1e-6
print('CENTRAL REST',central.value,flush=True)
bone=next(b for b in rig.data.bones if b.get('source_name')=='def_facePanel_M_0')
pb=rig.pose.bones[bone.name]
# source Y maps to Blender Z; verified coordinate transform from project
from io_snowdrop.coordinates import axis_matrix
from mathutils import Vector,Matrix
pb.location+=Matrix(axis_matrix(False))@Vector((0,.02,0))
bpy.context.view_layer.update()
print('CENTRAL DRIVEN',central.value,flush=True)
assert abs(central.value-.02)<1e-6
