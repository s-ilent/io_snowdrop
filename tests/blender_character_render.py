import bpy,sys,json,math
from pathlib import Path
from mathutils import Vector
args=sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,args[0])
from io_snowdrop.blender import import_models
root=Path(args[1]);case=args[2];out=Path(args[3])
names={'rayman':('chr_rayman_01',['chr_rayman_01_rig_realtime.mmb','chr_rayman_01_rig_realtime_hair.mmb']),
'classic':('chr_rayman_11',['chr_her_rayman_11_rig.mmb']),
'murphy':('chr_murphy_01',['chr_murphy_01_rig_realtime.mmb'])}
folder,files=names[case]
bpy.ops.wm.read_factory_settings(use_empty=True)
col,rig,warnings=import_models(bpy.context,[root/'steambot/baked/art/characters'/folder/'rig'/p for p in files],rig_mode='affine',compatible_skeletons=True,**({'eye_parallax_scale':float(args[4])} if len(args)>4 else {}))
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=True
scene.render.resolution_x=512;scene.render.resolution_y=512;scene.render.resolution_percentage=100
scene.render.threads_mode='FIXED';scene.render.threads=4
scene.world=bpy.data.worlds.new('Studio');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.12,.12,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
scene.view_settings.view_transform='AgX'
bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
pts=[obj.matrix_world@Vector(v) for obj in col.objects if obj.type=='MESH' and not obj.hide_render and ('close' not in args or obj.get('source_mesh') in ('msh_head','msh_eyeball','msh_eyebrows')) for v in obj.evaluated_get(dg).bound_box]
lo=Vector([min(p[i] for p in pts) for i in range(3)]);hi=Vector([max(p[i] for p in pts) for i in range(3)])
ctr=(lo+hi)/2;s=max(hi-lo);print('BOUNDS',lo,hi,flush=True)
def point(obj,where):obj.rotation_euler=(where-obj.location).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new('Camera');obj=bpy.data.objects.new('Camera',cam);scene.collection.objects.link(obj);scene.camera=obj
obj.location=ctr+Vector((.28,-1,.1))*s*3;point(obj,ctr);cam.type='ORTHO';cam.ortho_scale=s*1.18;cam.clip_end=max(100,s*10)
for name,pos,energy,size in [('Key',(-.9,-1.5,1.4),65,1.1),('Fill',(1,-1,.4),24,1.3),('Rim',(.4,1.3,1.1),90,1.)]:
 data=bpy.data.lights.new(name,'AREA');data.energy=energy*s*s;data.shape='DISK';data.size=s*size
 light=bpy.data.objects.new(name,data);scene.collection.objects.link(light);light.location=ctr+Vector(pos)*s;point(light,ctr)
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(out)
print('WARNINGS',warnings,flush=True)
bpy.ops.render.render(write_still=True)
