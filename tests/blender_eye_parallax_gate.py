"""Native Cycles numeric gate: blender -b -t 2 --python-exit-code 1 --python tests/blender_eye_parallax_gate.py."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import tempfile
import math
from mathutils import Vector
import numpy as np
from io_snowdrop.blender_eye_parallax import Nodes,march,eye_parallax,eye_parallax_group
from io_snowdrop.eye_surface import parallax_sample

with tempfile.TemporaryDirectory() as tmp:
    for height,ray in ((.5,(.2,-.1,0.)),(1.,(.2,-.1,0.)),(.63,(-.16,.21,0.)),(.25,(0.,0.,0.)),('gradient',(.2,-.1,0.)),('gradient',(-.3,.2,0.)),('frame',(.2,-.1,0.)),('group',(.2,-.1,0.))):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=False;scene.render.dither_intensity=0
        scene.render.resolution_x=scene.render.resolution_y=8;scene.render.resolution_percentage=100
        scene.world=bpy.data.worlds.new('World')
        scene.world.color=(0.,0.,0.)
        bpy.ops.mesh.primitive_plane_add(size=4.)
        plane=bpy.context.object
        mat=bpy.data.materials.new('POM numerical test');mat.use_nodes=True;plane.data.materials.append(mat)
        tree=mat.node_tree;n=Nodes(tree,'Fixed test ray')
        uv=(.25,.5,0.)
        image=bpy.data.images.new('Height',width=4,height=4,float_buffer=True)
        image.colorspace_settings.name='Non-Color'
        values=np.full((4,4),.5 if height in ('frame','group') else 0. if height=='gradient' else height,dtype=float)
        if height=='gradient':
            values=np.array([[.12,.18,.32,.66],[.23,.36,.49,.72],[.4,.55,.68,.81],[.44,.6,.78,.9]])
        rgba=np.ones((4,4,4));rgba[:,:,:3]=values[:,:,None];image.pixels[:]=rgba.ravel();image.update()
        def read(p):
            x,y=(p[0]%1)*4-.5,(p[1]%1)*4-.5
            i,j=math.floor(x),math.floor(y);a,b=x-i,y-j
            return ((1-b)*((1-a)*values[j%4,i%4]+a*values[j%4,(i+1)%4])
                    +b*((1-a)*values[(j+1)%4,i%4]+a*values[(j+1)%4,(i+1)%4]))
        if height in ('frame','group'):
            # Source frame with identity correction on an XY plane.
            mesh=plane.data
            mesh.uv_layers.active.name='UV0'
            for loop in mesh.loops:
                p=mesh.vertices[loop.vertex_index].co
                mesh.uv_layers.active.data[loop.index].uv=((p.x+2)/4,(p.y+2)/4)
            attr=mesh.attributes.new('snowdrop_tangent_correction','FLOAT_VECTOR','CORNER')
            for row in attr.data:row.vector=(1.,0.,1.)
            attr=mesh.attributes.new('snowdrop_bitangent_sign','FLOAT','CORNER')
            for row in attr.data:row.value=1.
            hit,h=(eye_parallax_group if height=='group' else eye_parallax)(tree,uv,image,.1)
            ray=(-.025,-.02,0.) # camera at (.5,-.4,2), plane +Z
        else:hit,h=march(n,uv,ray,image)
        split=n.node('ShaderNodeSeparateXYZ');n.connect(hit,split.inputs[0])
        color=n.xyz(split.outputs[0],split.outputs[1],h)
        emit=n.node('ShaderNodeEmission');n.connect(color,emit.inputs[0])
        tree.links.new(emit.outputs[0],next(a for a in tree.nodes if a.type=='OUTPUT_MATERIAL').inputs['Surface'])
        bpy.ops.object.camera_add(location=(0,0,2));cam=bpy.context.object
        cam.data.type='ORTHO';cam.data.ortho_scale=1.;scene.camera=cam
        if height in ('frame','group'):
            cam.location=(.5,-.4,2);cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
        scene.render.image_settings.file_format='OPEN_EXR';scene.render.image_settings.color_depth='32'
        scene.render.filepath=str(Path(tmp)/'test.exr')
        bpy.ops.render.render(write_still=True)
        result=bpy.data.images.load(scene.render.filepath,check_existing=False)
        pixels=np.array(result.pixels[:]).reshape(8,8,4)[...,:3]
        got=pixels[2:6,2:6].mean(axis=(0,1))
        # Same fixed full ray as reference: (-x/z,y/z) with scale=1.
        expected,hh=parallax_sample(uv[:2],read,(-ray[0],ray[1],1.),scale=1.,distance=0.,max_distance=10.,samples=12,noise=1.)
        want=np.array((*expected,hh))
        error=float(np.max(np.abs(got-want)))
        print('POM NUMERIC',height,ray,got.tolist(),want.tolist(),error,flush=True)
        assert error<2e-5,(got,want,error)
