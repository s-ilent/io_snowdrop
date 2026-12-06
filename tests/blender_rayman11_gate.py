"""Native acceptance: blender -b --python-exit-code 1 --python tests/blender_rayman11_gate.py -- /path/to/chr_rayman_11"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import json
from io_snowdrop.mmb24 import decode, FormatError
from io_snowdrop.skeleton_merge import merge_compatible
from io_snowdrop.blender import import_models
from io_snowdrop.topology import reconstruct

root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
paths=[root/'rig'/'chr_her_rayman_11_rig.mmb',root/'rig'/'chr_her_rayman_11_costumeshop_rig.mmb']
counts=(16772,16800)
decoded=[]
for p,n in zip(paths,counts):
    raw=p.read_bytes();source={}
    bones,aux,meshes=decode(raw,lod_mode='logical',source=source)
    assert sum(len(m.positions) for m in meshes)==n
    assert len(meshes)==8
    cloth=next(m for m in meshes if m.name=='msh_clothes_11')
    assert len(cloth.extra_colors)==1 and len(cloth.extra_colors[0])==len(cloth.positions)
    decoded.append((p,bones,aux,meshes))
try:merge_compatible(decoded)
except FormatError:pass
else:raise AssertionError('main and shop must remain distinct')
for p,n in zip(paths,counts):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col,rig,warnings=import_models(bpy.context,[p],rig_mode='auto',compatible_skeletons=True,
        textures=str(root/'textures'),use_legacy_preview=False,deduplicate=False)
    objects=[o for o in col.objects if o.type=='MESH']
    assert len(objects)==8 and sum(o['source_vertex_count'] for o in objects)==n
    sources={m.name:m for m in next(row[3] for row in decoded if row[0]==p)}
    for obj in objects:
        expected=reconstruct(sources[obj['source_mesh']])
        assert [v.value for v in obj.data.attributes['snowdrop_source_point'].data]==expected.points
        assert len(obj.data.vertices)==len(expected.points)
    cloth=next(o for o in objects if o['source_mesh']=='msh_clothes_11')
    assert cloth.data.color_attributes.get('Color0') and cloth.data.color_attributes.get('Color1')
    assert len(cloth.data.vertices)==5942 and cloth['snowdrop_joined_boundary_edges']==976
    for row in json.loads(col['snowdrop_source_model_texts']):
        assert json.loads(bpy.data.texts[row['text']].as_string())['schema']=='snowdrop.mmb.source/1'
    print('RAYMAN11 NATIVE PASS',p.name,n)
