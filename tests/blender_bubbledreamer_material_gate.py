"""Verify native graph assignment on the original Bubbledreamer realtime MMB.
Run Blender background with -- <extracted resource root>.
Missing original textures are allowed and must remain diagnostic.
"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender import import_models
root=Path(sys.argv[sys.argv.index('--')+1])
model=root/'steambot/baked/art/characters/chr_bubbledreamer_01/rig/chr_bubbledreamer_01_rig_realtime.mmb'
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,[model],rig_mode='affine',resource_root=str(root),use_legacy_preview=False)
summary=json.loads(col['source_material_summary'])
print('MATERIAL SUMMARY',json.dumps(summary),flush=True)
print('DIAGNOSTICS',json.dumps(warnings),flush=True)
assert len(summary)==8,summary
assert all(r['kind']=='native' for r in summary),summary
assert not any('invalid shader input declaration' in w for w in warnings),warnings
hair=[m for obj in col.objects if obj.type=='MESH' and obj.get('source_mesh')=='msh_hair' for m in obj.data.materials]
assert len(hair)==1
record=json.loads(hair[0]['snowdrop_native_material'])
assert record['hair_surface']['root_to_tip']['histogram']['bias']==-1.
assert any('name' in p and p['name'] is None for p in record['inputs'])
print('BUBBLEDREAMER MATERIAL GATE PASS',len(summary),flush=True)
