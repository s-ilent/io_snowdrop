"""Local Rayman 01 acceptance gate; never uploads data. Blender 4.5+.

blender -b --factory-startup --python-exit-code 1 --python tests/blender_character.py -- body.mmb hair.mmb [texture_dir] [--report report.json] [--save-blend character.blend]
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Matrix, Vector, Quaternion
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from io_snowdrop.blender import import_models
from io_snowdrop.mmb24 import decode
from io_snowdrop.rig import rest_frames, names_for
from io_snowdrop.topology import reconstruct

AXIS = Matrix(((-1,0,0),(0,0,-1),(0,1,0)))
TOL = 1e-4


def evaluated(obj):
    e = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = e.to_mesh()
    try:
        return [v.co.copy() for v in mesh.vertices]
    finally:
        e.to_mesh_clear()


def max_distance(a, b):
    assert len(a) == len(b)
    return max(((x-y).length for x,y in zip(a,b)), default=0.)


def matrix_error(a,b):
    return max(abs(a[i][j]-b[i][j]) for i in range(4) for j in range(4))


def gate(args, report):
    paths=[args.body.resolve(),args.hair.resolve()]
    decoded=[]
    for path in paths:
        data=path.read_bytes()
        report['inputs'].append({'name':path.name,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)})
        decoded.append((path,*decode(data)))
    bones=decoded[0][1]; names=names_for(bones)
    expected={(str(p),m.name):m for p,_,_,meshes in decoded for m in meshes}
    frames,_,_,_=rest_frames(bones,list(expected.values()))
    col,rig,warnings=import_models(bpy.context,paths,textures=str(args.texture_dir.resolve()) if args.texture_dir else '',
        reconstruct_topology=not args.keep_render_topology)
    assert col['snowdrop_reconstruct_topology']==(not args.keep_render_topology)
    objs=[o for o in col.objects if o.type=='MESH']
    report['material_warnings']=warnings
    hidden=[o for o in objs if o.hide_get()]
    assert {o['source_mesh'] for o in hidden}=={'msh_helico','msh_hair_helico'}
    assert all(o.hide_render for o in hidden)
    for o in hidden: o.hide_set(False)
    bpy.context.view_layer.update()
    assert sum(len(c.bones) for c in rig.data.collections)==250
    assert len(objs)==10 and len(expected)==12
    assert {(p,o['source_mesh']) for o in objs for p in json.loads(o['source_paths'])}==set(expected)
    assert len(rig.data.bones)==len(bones)==250
    assert sum(o['source_vertex_count'] for o in objs)==35949
    assert sum(len(o.data.polygons) for o in objs)==58305
    basis=AXIS.to_4x4(); rest=[basis@Matrix(m)@basis.inverted() for m in frames]
    max_bone=0.
    for i,b in enumerate(bones):
        actual=rig.data.bones[names[i]]
        assert (actual.parent.name if actual.parent else None)==(names[b.parent] if b.parent>=0 else None),names[i]
        max_bone=max(max_bone,matrix_error(actual.matrix_local,rest[i]))
    report['max_bone_matrix_error']=max_bone
    assert max_bone<TOL,max_bone
    bpy.context.view_layer.update()
    shape_count=0; source_by_obj={}; pos_by_obj={}
    for obj in objs:
        src=expected[(obj['source_path'],obj['source_mesh'])];source_by_obj[obj.name]=src
        topology=reconstruct(src,enabled=not args.keep_render_topology)
        assert obj['snowdrop_reconstruct_topology']==(not args.keep_render_topology)
        if args.keep_render_topology:
            assert len(obj.data.vertices)==len(src.positions)
        ids=[v.value for v in obj.data.attributes['snowdrop_source_point'].data]
        corner_ids=[v.value for v in obj.data.attributes['snowdrop_source_vertex'].data]
        assert ids==topology.points
        assert corner_ids==[i for a,b,c in src.triangles for i in (a,c,b)]
        assert obj['snowdrop_joined_boundary_edges']==topology.joined_edges
        pos=[AXIS@Vector(src.positions[i]) for i in ids];pos_by_obj[obj.name]=pos
        row={'mesh':obj['source_mesh'],'vertices':len(pos),'triangles':len(src.triangles),'morphs':len(src.morphs)}
        report['meshes'].append(row)
        assert len(obj.data.vertices)==len(pos) and len(obj.data.polygons)==len(src.triangles)
        assert [tuple(p.vertices) for p in obj.data.polygons]==[(a,c,b) for a,b,c in topology.triangles]
        assert obj.modifiers[0].object==rig and len(obj.data.materials)==1
        row['base_error']=max_distance([v.co for v in obj.data.vertices],pos)
        row['rest_error']=max_distance(evaluated(obj),pos)
        assert max(row['base_error'],row['rest_error'])<TOL,row
        for v,w in zip(obj.data.vertices,(src.weights[i] for i in ids)):
            actual={obj.vertex_groups[g.group].name:g.weight for g in v.groups}
            exp={names[i]:weight for i,weight in w}
            assert actual.keys()==exp.keys() and all(abs(actual[k]-exp[k])<1e-6 for k in exp),(obj.name,v.index)
        assert len(obj.data.uv_layers)==len(src.uv_layers)
        uv_error=0.
        for i,uv in enumerate(src.uv_layers):
            for loop in obj.data.loops:
                a=obj.data.uv_layers[f'UV{i}'].data[loop.index].uv
                u,v=uv[corner_ids[loop.index]];b=(u,1-v);uv_error=max(uv_error,abs(a.x-b[0]),abs(a.y-b[1]))
        row['uv_error']=uv_error;assert uv_error<1e-5,row
        tangent=obj.data.attributes['snowdrop_tangent'];sign=obj.data.attributes['snowdrop_bitangent_sign']
        assert tangent.domain=='CORNER' and sign.domain=='CORNER'
        assert len(tangent.data)==len(corner_ids)==len(sign.data)
        expected_tangents=[src.tangents[i] for i in corner_ids]
        tangent_error=max((max(abs(a-b) for a,b in zip(item.vector,(-x,-z,y))) for item,(x,y,z,w) in zip(tangent.data,expected_tangents)),default=0.)
        sign_error=max((abs(item.value-t[3]) for item,t in zip(sign.data,expected_tangents)),default=0.)
        if any(n.type=='TEX_IMAGE' and n.label=='packed_normal' for n in obj.data.materials[0].node_tree.nodes):
            assert obj.data.attributes['snowdrop_tangent_correction'].domain=='CORNER'
            assert any(n.type=='NORMAL_MAP' for n in obj.data.materials[0].node_tree.nodes)
        row['tangent_error']=tangent_error;row['bitangent_sign_error']=sign_error
        assert max(tangent_error,sign_error)<1e-6,row
        assert obj.data.uv_layers.active.name=='UV0' and obj.data.uv_layers['UV0'].active_render
        assert all(n.uv_map=='UV0' for n in obj.data.materials[0].node_tree.nodes if n.type=='UVMAP')
        row['image_nodes']=[n.image.name for n in obj.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE' and n.image]
        if src.morphs:
            keys=obj.data.shape_keys.key_blocks
            assert len(keys)==len(src.morphs)+1;shape_count+=len(src.morphs)
            row['morph_errors']={}
            for name,deltas in src.morphs.items():
                keys[name].value=1; bpy.context.view_layer.update()
                err=max_distance(evaluated(obj),[p+AXIS@Vector(deltas[i]) for p,i in zip(pos,ids)])
                keys[name].value=0
                row['morph_errors'][name]=err
                assert err<TOL,(obj.name,name,err)
    report['shape_count']=shape_count;assert shape_count==42
    # Test rotations through the actual hierarchy, not just a translated leaf.
    weighted={i for src in source_by_obj.values() for row in src.weights for i,w in row if w>0}
    child=next(i for i in sorted(weighted) if bones[i].parent in weighted)
    parent=bones[child].parent
    deltas={parent:Quaternion((0,0,1),.23).to_matrix().to_4x4(),child:Quaternion((1,0,0),-.31).to_matrix().to_4x4()}
    for i,d in deltas.items():
        pb=rig.pose.bones[names[i]];pb.rotation_mode='QUATERNION';pb.rotation_quaternion=d.to_quaternion()
    bpy.context.view_layer.update()
    posed=[]; deform=[]
    for i,b in enumerate(bones):
        local=rest[i] if b.parent<0 else rest[b.parent].inverted()@rest[i]
        p=(local if b.parent<0 else posed[b.parent]@local)@deltas.get(i,Matrix.Identity(4))
        posed.append(p);deform.append(p@rest[i].inverted())
    pose_errors={}; movement=0.
    for obj in objs:
        src=source_by_obj[obj.name];pos=pos_by_obj[obj.name]
        wanted=[sum((deform[i]@p*w for i,w in weights),Vector((0,0,0))) for p,weights in zip(pos,(src.weights[v.value] for v in obj.data.attributes['snowdrop_source_point'].data))]
        movement=max(movement,max_distance(wanted,pos))
        pose_errors[obj.name]=max_distance(evaluated(obj),wanted)
    report['pose']={'bones':[names[parent],names[child]],'max_expected_motion':movement,'mesh_errors':pose_errors}
    assert movement>1e-4 and max(pose_errors.values())<TOL,report['pose']
    for i in deltas:rig.pose.bones[names[i]].matrix_basis=Matrix.Identity(4)
    bpy.context.view_layer.update()
    for o in hidden: o.hide_set(True)
    if args.save_blend:
        assert not args.save_blend.exists(),'refusing to overwrite blend file'
        args.save_blend.parent.mkdir(parents=True,exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend.resolve()))
    report['status']='PASS'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('body',type=Path);ap.add_argument('hair',type=Path);ap.add_argument('texture_dir',nargs='?',type=Path)
    ap.add_argument('--report',type=Path);ap.add_argument('--save-blend',type=Path)
    ap.add_argument('--keep-render-topology',action='store_true',help='Exercise source render topology without welding; material correction remains enabled')
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    report={'status':'FAIL','blender':bpy.app.version_string,'inputs':[],'meshes':[]}
    try:gate(args,report)
    except Exception:
        report['exception']=traceback.format_exc();raise
    finally:
        if args.report:args.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print('Snowdrop real character gate',report['status'])

if __name__=='__main__':main()
