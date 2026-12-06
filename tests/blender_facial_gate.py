"""Blender 4.5+: --python tests/blender_facial_gate.py -- visuals clip body hair [--textures dir] [--raw-axes]"""
import argparse
import json
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from mathutils import Matrix, Vector, Quaternion
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action
from io_snowdrop.anim_container import parse, inspect_binding
from io_snowdrop.acl5 import open_clip, bound_locals
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import rows, source_globals, skin_positions
from io_snowdrop.native_bindings import FacialInput
from io_snowdrop.facial_stage import weight

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('visuals');p.add_argument('clip');p.add_argument('models',nargs='+');p.add_argument('--textures',default='');p.add_argument('--raw-axes',action='store_true');p.add_argument('--all-samples',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);paths=list(map(Path,a.models))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.render.fps=24;bpy.context.scene.render.fps_base=1
col,rig,_=import_models(bpy.context,paths,textures=a.textures,raw_axes=a.raw_axes,rig_mode='affine',native_graph=a.visuals,native_facial=True)
assert col['source_facial_driver_count']==42
clip=parse(Path(a.clip).read_bytes());acl=open_clip(clip)
import_action(bpy.context,rig,a.clip)
sources={}
for path in paths:
    bones,_,meshes=decode(path.read_bytes())
    for m in meshes:sources[str(path),m.name]=(bones,m)
axis=Matrix.Identity(3) if a.raw_axes else Matrix(((-1,0,0),(0,0,-1),(0,1,0)))
max_weight=max_vertex=0.;negative=0;nonzero=0
for i in range(acl.frames) if a.all_samples else sorted({0,acl.frames//2,acl.frames-1}):
    f=1+i*24/acl.rate;bpy.context.scene.frame_set(math.floor(f),subframe=f-math.floor(f))
    bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
    count=0;shape_count=0
    for obj in col.objects:
        if obj.type!='MESH':continue
        bones,m=sources[obj['source_path'],obj['source_mesh']]
        locals_=bound_locals(clip,acl,i,bones,[rows(b.matrix) for b in bones]);by_name={b.name:j for j,b in enumerate(bones)}
        lookup={name:j for j,name in enumerate(clip.names)};samples=acl.sample(i);weights={}
        if 'snowdrop_source_facial_bindings' in obj:
            keys=obj.data.shape_keys.evaluated_get(dg)
            for r in json.loads(obj['snowdrop_source_facial_bindings']):
                src=r['source'];name=r['shape']
                if isinstance(src,dict):
                    src=FacialInput(**src)
                    if src.bone in lookup:
                        q,t,s=samples[lookup[src.bone]];rotation=Quaternion((q[3],*q[:3])).to_euler('XYZ')
                    else:
                        t,q,s=Matrix(locals_[by_name[src.bone]]).decompose();rotation=q.to_euler('XYZ')
                    value=weight(src,t,rotation,s)
                else:value=src
                max_weight=max(max_weight,abs(keys.key_blocks[name].value-value));negative+=value < -1e-4;nonzero+=abs(value)>1e-4
                weights[name]=value;shape_count+=1
        expected=skin_positions(m,source_globals(bones,locals_),weights)
        evaluated=obj.evaluated_get(dg);mesh=evaluated.to_mesh()
        try:
            ids=[r.value for r in obj.data.attributes['snowdrop_source_point'].data]
            assert obj['source_vertex_count']==len(expected) and len(mesh.vertices)==len(ids)
            for v,p in zip(mesh.vertices,(expected[i] for i in ids)):max_vertex=max(max_vertex,(v.co-axis@Vector(p)).length);count+=1
        finally:evaluated.to_mesh_clear()
    assert sum(o['source_vertex_count'] for o in col.objects if o.type=='MESH')==35949
    assert count==sum(len(o.data.vertices) for o in col.objects if o.type=='MESH') and shape_count==42,(count,shape_count)
    assert max_weight<1e-4 and max_vertex<1e-4,(i,max_weight,max_vertex)
    print('FACIAL GATE PASS',i,count,shape_count,max_weight,max_vertex)
print('FACIAL GATE SUMMARY',max_weight,max_vertex,'negative',negative,'nonzero',nonzero)
