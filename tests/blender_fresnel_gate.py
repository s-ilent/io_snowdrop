"""Compare the material adapter's Fresnel coverage expression in Cycles."""
from pathlib import Path
import sys,tempfile,math
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import numpy as np
from io_snowdrop.blender_surface_preview import apply_surface_preview
from mathutils import Vector

with tempfile.TemporaryDirectory() as tmp:
    for position in ((0.,0.,2.),(1.,0.,.5),(2.,0.,.2)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=4
        scene.cycles.use_denoising=False;scene.render.dither_intensity=0
        scene.render.resolution_x=scene.render.resolution_y=8;scene.render.resolution_percentage=100
        bpy.ops.mesh.primitive_plane_add(size=8.)
        mat=bpy.data.materials.new('Fresnel test');mat.use_nodes=True;bpy.context.object.data.materials.append(mat)
        tree=mat.node_tree;shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
        inputs=[dict(name=k,value_type='float',scalar_candidate=v) for k,v in
                [('Alpha',.75),('Fresnel_Amount',.6),('Fresnel_InOpacity',.2),('Fresnel_OutOpacity',.8)]]
        rec={'inputs':inputs,'surface_routes':{'opacity':{'mode':'fresnel','texture':None,'amount':'Fresnel_Amount','inner':'Fresnel_InOpacity','outer':'Fresnel_OutOpacity'}}}
        warnings=[];apply_surface_preview(mat,shader,{'native_material':rec},warnings)
        assert not warnings,warnings
        result=shader.inputs['Alpha'].links[0].from_socket
        emit=tree.nodes.new('ShaderNodeEmission');tree.links.new(result,emit.inputs[0])
        tree.links.new(emit.outputs[0],next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').inputs['Surface'])
        bpy.ops.object.camera_add(location=position);cam=bpy.context.object
        cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.data.type='ORTHO';cam.data.ortho_scale=.1;scene.camera=cam
        scene.render.image_settings.file_format='OPEN_EXR';scene.render.image_settings.color_depth='32'
        scene.render.filepath=str(Path(tmp)/'fresnel.exr')
        bpy.ops.render.render(write_still=True)
        im=bpy.data.images.load(scene.render.filepath,check_existing=False)
        got=float(np.array(im.pixels[:]).reshape(8,8,4)[2:6,2:6,:3].mean())
        angle=1-position[2]/math.sqrt(sum(x*x for x in position));t=max(0.,min(1.,(angle-.4)/.6))
        want=.75*(.2+.6*t*t*(3-2*t))
        err=abs(got-want);print('FRESNEL NUMERIC',position,got,want,err,flush=True)
        assert err<2e-5,(got,want)
