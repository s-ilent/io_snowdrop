"""Run Blender in background with --python-exit-code 1 --python tests/blender_barbara_gate.py -- /path/to/chr_barbara_01."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import bpy
import numpy as np
from io_snowdrop.blender import import_models
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import source_globals,skin_positions

root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
paths=[root/'rig'/f'chr_barbara_01_rig_realtime{suffix}.mmb' for suffix in ('','_clothes','_hair')]
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,paths,raw_axes=True,rig_mode='auto',
    compatible_skeletons=True,deduplicate=False,use_legacy_preview=False,textures=str(root/'textures'))
assert col['source_rig_mode']=='affine'
merge=json.loads(col['source_skeleton_merge'])
assert len(rig.data.bones)>=299 and rig['source_control_count']==299
assert len(merge['files'])==3
mesh_objects=[o for o in col.objects if o.type=='MESH']
assert len(mesh_objects)==15
assert sum(o['source_vertex_count'] for o in mesh_objects)==103683
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
max_error=0.
for path in paths:
    bones,_,meshes=decode(path.read_bytes(),lod_mode='logical')
    g=source_globals(bones)
    for mesh in meshes:
        matches=[o for o in mesh_objects if o['source_path']==str(path) and o['source_mesh']==mesh.name]
        assert len(matches)==1
        obj=matches[0];evaluated=obj.evaluated_get(dg);result=evaluated.to_mesh()
        try:
            coords=np.empty(len(result.vertices)*3,dtype=np.float32);result.vertices.foreach_get('co',coords)
            ids=[r.value for r in obj.data.attributes['snowdrop_source_point'].data]
            expected=np.asarray(skin_positions(mesh,g))[ids]
            assert len(result.vertices)==len(ids) and obj['source_vertex_count']==len(mesh.positions)
            max_error=max(max_error,float(np.max(np.abs(coords.reshape(-1,3)-expected))))
            assert obj['source_mesh_flag']==mesh.metadata['mesh_flag']
        finally:evaluated.to_mesh_clear()
assert max_error<1e-4,max_error
print('BARBARA COMBINED SOURCE-POSE PASS',max_error)
