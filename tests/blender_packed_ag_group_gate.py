"""Compare grouped and flat native packed normal/direction calculations in Cycles."""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from io_snowdrop.blender_native_material import _decode_ag,packed_ag_group
from io_snowdrop.material_channels import unpack_normal_and_ao

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=False
scene.render.dither_intensity=0;scene.render.resolution_x=scene.render.resolution_y=8
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='OPEN_EXR'
scene.render.image_settings.color_depth='32'
bpy.ops.mesh.primitive_plane_add(size=4.)
plane=bpy.context.object
attr=plane.data.attributes.new('snowdrop_tangent_correction','FLOAT_VECTOR','CORNER')
for v in attr.data:v.vector=(.8,.6,-1.)
bpy.ops.object.camera_add(location=(0,0,2));scene.camera=bpy.context.object
scene.camera.data.type='ORTHO';scene.camera.data.ortho_scale=1.
with tempfile.TemporaryDirectory() as tmp:
    def render(role,correction,grouped,rgba):
        mat=bpy.data.materials.new('AG parity');mat.use_nodes=True
        plane.data.materials.clear();plane.data.materials.append(mat)
        tree=mat.node_tree
        image=bpy.data.images.new('Packed AG',width=1,height=1,alpha=True,float_buffer=True)
        image.colorspace_settings.name='Non-Color';image.alpha_mode='CHANNEL_PACKED'
        image.pixels[:]=rgba;image.update()
        tex=tree.nodes.new('ShaderNodeTexImage');tex.image=image
        make=packed_ag_group if grouped else _decode_ag
        output=make(tree,tex.outputs['Color'],tex.outputs['Alpha'],role,correction)
        emit=tree.nodes.new('ShaderNodeEmission');tree.links.new(output,emit.inputs[0])
        tree.links.new(emit.outputs[0],next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').inputs['Surface'])
        p=Path(tmp)/'ag.exr';scene.render.filepath=str(p);bpy.ops.render.render(write_still=True)
        result=bpy.data.images.load(str(p),check_existing=False)
        pixels=np.array(result.pixels[:]).reshape(8,8,4)[...,:3]
        out=pixels[2:6,2:6].mean(axis=(0,1))
        bpy.data.images.remove(result)
        return out
    for role in ('native_normal','hair_direction'):
        for correction in (False,True):
            for rgba in ((.3,.65,.4,.7),(.5,.5,.2,.5)):
                flat=render(role,correction,False,rgba)
                grouped=render(role,correction,True,rgba)
                error=float(np.max(np.abs(grouped-flat)))
                print('AG GROUP PARITY',role,correction,rgba,flat.tolist(),grouped.tolist(),error,flush=True)
                assert error<2e-6
