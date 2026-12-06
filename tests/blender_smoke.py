"""Run with blender -b --factory-startup --python-exit-code 1 --python tests/blender_smoke.py."""
from pathlib import Path
import sys,tempfile
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_import import fixture
from io_snowdrop.blender import import_models
from io_snowdrop import register,unregister
from io_snowdrop.blender_action import animation_target_error, active_rig

register()
try:
    assert bpy.ops.import_scene.snowdrop_character.get_rna_type().properties['rig_mode'].default=='affine'
    assert bpy.ops.snowdrop.browser_review.get_rna_type().properties['rig_mode'].default=='affine'
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory); model=root/'test.mmb';model.write_bytes(fixture());second=root/'second.mmb';second.write_bytes(model.read_bytes())
        image=bpy.data.images.new('fixture',2,2);image.generated_color=(.5,.2,.1,1);image.filepath_raw=str(root/'diffuse.png');image.file_format='PNG';image.save();bpy.data.images.remove(image)
        (root/'snowdrop_materials.json').write_text('{"mesh":{"base_color":"diffuse.png","packed_material":"diffuse.png"}}')
        col,rig,warnings=import_models(bpy.context,[model,second],raw_axes=True,deduplicate=False,pack_textures=True)
        assert len(rig.data.bones)==1 and not warnings
        obj=next(o for o in col.objects if o.type=='MESH')
        assert len(obj.data.vertices)==3 and len(obj.data.polygons)==1
        assert 'Neutral bind' in animation_target_error(rig)
        assert 'Reimport' in animation_target_error(rig)
        bpy.context.view_layer.objects.active=obj
        assert active_rig(bpy.context)==rig
        bpy.context.view_layer.objects.active=rig
        assert len(obj.data.shape_keys.key_blocks)==2
        assert obj.modifiers[0].object==rig and obj.vertex_groups[0].name=='root'
        meshes=[o for o in col.objects if o.type=='MESH'];assert len(meshes)==2
        images=[{n.label:n.image for n in o.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE'} for o in meshes]
        assert images[0]==images[1] and images[0]['base_color']!=images[0]['packed_material']
        assert all(i.packed_file for i in images[0].values())
        assert images[0]['base_color'].colorspace_settings.name=='sRGB'
        assert images[0]['packed_material'].colorspace_settings.name=='Non-Color'
        assert len(obj.data.uv_layers)==1
        assert obj.data.uv_layers.active.name=='UV0'
        assert obj.data.uv_layers['UV0'].active_render
        expected=[(0.,1.),(1.,1.),(0.,0.)]
        for loop,coord in zip(obj.data.loops,obj.data.uv_layers['UV0'].data):
            assert (coord.uv-Vector(expected[loop.vertex_index])).length<1e-6
        assert all(n.uv_map=='UV0' for n in obj.data.materials[0].node_tree.nodes if n.type=='UVMAP')
        assert not any(n.type=='VECT_MATH' for n in obj.data.materials[0].node_tree.nodes)
        def evaluated():
            bpy.context.view_layer.update(); e=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=e.to_mesh()
            try:return [v.co.copy() for v in m.vertices]
            finally:e.to_mesh_clear()
        before=evaluated();assert all((a-b).length<1e-5 for a,b in zip(before,[Vector((0,0,0)),Vector((1,0,0)),Vector((0,1,0))]))
        obj.data.shape_keys.key_blocks['smile'].value=1
        after=evaluated();assert all((b-a-Vector((.125,0,0))).length<1e-5 for a,b in zip(before,after))
        rig.pose.bones['root'].location.x=.25
        posed=evaluated();assert all((b-a-Vector((.25,0,0))).length<1e-5 for a,b in zip(after,posed))
        print('Snowdrop Blender smoke PASS: rest, morph, skin and material')
finally:unregister()
