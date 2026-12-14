"""Render recovered root-to-tip factors through actual Cycles nodes."""
from pathlib import Path
import sys,tempfile,struct
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import numpy as np
from io_snowdrop.blender_surface_extensions import apply_hair_histogram
from io_snowdrop.hair_surface import histogram

cases=[(0.,.4,1.),(.2,.4,1.),(.5,.4,1.),(1.,.4,1.),(.3,.9,.4),
       (.9,.9,.4),(.5,.4,0.),(.8,1.2,2.)]
with tempfile.TemporaryDirectory() as tmp:
    for red,pos,contrast in cases:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=4
        scene.cycles.use_denoising=False;scene.render.dither_intensity=0
        scene.render.resolution_x=scene.render.resolution_y=8;scene.render.resolution_percentage=100
        bpy.ops.mesh.primitive_plane_add(size=2.)
        mat=bpy.data.materials.new('Histogram');mat.use_nodes=True;bpy.context.object.data.materials.append(mat)
        tree=mat.node_tree;shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        im=bpy.data.images.new('Hair map',2,2,float_buffer=True);im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set([red,0.,0.,1.]*4);im.update()
        tex=tree.nodes.new('ShaderNodeTexImage');tex.image=im
        mix=tree.nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(0.,0.,0.,1.)
        mix.inputs[2].default_value=(1.,1.,1.,1.);tree.links.new(mix.outputs[0],shader.inputs['Base Color'])
        words=list(struct.unpack('<2I',struct.pack('<2f',pos,contrast)))
        rec={'inputs':[dict(name='Root-to-Tip BC',value_type='float2',value={'tag':72,'words':words})],
             'hair_surface':{'root_to_tip':{'histogram':{'bias':-1.,'word':60,'storage_mode':0}}}}
        warnings=[];assert apply_hair_histogram(mat,shader,{'native_hair':tex},rec,warnings)
        assert not warnings,warnings
        result=mix.inputs[0].links[0].from_socket
        emit=tree.nodes.new('ShaderNodeEmission');tree.links.new(result,emit.inputs[0])
        tree.links.new(emit.outputs[0],next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').inputs['Surface'])
        bpy.ops.object.camera_add(location=(0,0,2));cam=bpy.context.object
        cam.rotation_euler=(0,0,0);cam.data.type='ORTHO';cam.data.ortho_scale=.1;scene.camera=cam
        scene.render.image_settings.file_format='OPEN_EXR';scene.render.image_settings.color_depth='32'
        scene.render.filepath=str(Path(tmp)/'histogram.exr');bpy.ops.render.render(write_still=True)
        result_img=bpy.data.images.load(scene.render.filepath,check_existing=False)
        got=float(np.array(result_img.pixels[:]).reshape(8,8,4)[2:6,2:6,:3].mean())
        want=histogram(red,pos,contrast,-1.)
        err=abs(got-want);print('HISTOGRAM NUMERIC',red,pos,contrast,got,want,err,flush=True)
        assert err<2e-5,(got,want)
