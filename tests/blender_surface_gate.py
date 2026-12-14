import sys,json
from pathlib import Path
sys.path.insert(0,sys.argv[sys.argv.index('--')+1])
from io_snowdrop.blender import import_models
import bpy
root=Path(sys.argv[sys.argv.index('--')+2]);case=sys.argv[sys.argv.index('--')+3]
base=root/'steambot/baked/art/characters'
for name,files in {
 'classic':('chr_rayman_11',['chr_her_rayman_11_rig.mmb']),
 'shop':('chr_rayman_11',['chr_her_rayman_11_costumeshop_rig.mmb']),
 'murphy':('chr_murphy_01',['chr_murphy_01_rig_realtime.mmb']),
 'rayman':('chr_rayman_01',['chr_rayman_01_rig_realtime.mmb','chr_rayman_01_rig_realtime_hair.mmb'])
}.items():
 if case not in (name,'all'):continue
 bpy.ops.wm.read_factory_settings(use_empty=True)
 folder,mm=files;paths=[base/folder/'rig'/f for f in mm]
 col,rig,warnings=import_models(bpy.context,paths,rig_mode='affine',compatible_skeletons=True,eye_parallax_scale=0.003333333333 if 'pom' in sys.argv else 0.)
 summary=json.loads(col['source_material_summary'])
 print('MATERIALS',name,json.dumps(summary),flush=True)
 print('WARNINGS',name,json.dumps(warnings),flush=True)
 assert all(x['kind']=='native' for x in summary),summary
 assert all(x['image_roles'] for x in summary),summary
 assert 'snowdrop_auto_material_source_text' in col
 # all classic and murphy sections must have linked base color
 if name!='rayman':
  for obj in col.objects:
   if obj.type=='MESH':
    for mat in obj.data.materials:
     shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
     assert shader.inputs['Base Color'].is_linked,mat.name
 for obj in col.objects:
  if obj.type!='MESH':continue
  for mat in obj.data.materials:
   shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
   rec=json.loads(mat['snowdrop_native_material'])
   route=rec.get('surface_routes',{})
   if route.get('opacity',{}).get('texture'):
    assert shader.inputs['Alpha'].is_linked,(name,obj.name)
   if name=='murphy' and rec['mesh']=='msh_wings':
    assert shader.inputs['Alpha'].is_linked
    assert shader.inputs['Alpha'].links[0].from_node.inputs[1].default_value==1.
   if route.get('sss'):
    from io_snowdrop.surface_routes import parameter
    dist=parameter(rec,'SSS_PathDistance')
    if dist and any(n.label=='packed_material' for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'):
     assert shader.inputs['Subsurface Weight'].is_linked and shader.inputs['Subsurface Scale'].is_linked,(name,obj.name)
   if rec.get('hair_surface'):
    assert shader.inputs['Tangent'].is_linked and shader.inputs['Anisotropic'].default_value==.5
    assert abs(shader.inputs['Roughness'].default_value-parameter(rec,'Roughness'))<1e-6
   if rec.get('eye_surface'):
    assert shader.inputs['Coat Normal'].is_linked and shader.inputs['Normal'].is_linked
    assert mat.get('snowdrop_eye_source_parallax')==parameter(rec,'Parallax')
    if 'pom' in sys.argv:
     assert abs(mat['snowdrop_eye_parallax_preview_scale']-.01)<1e-7
     textures={n.label:n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.label!='POM Height.R'}
     assert textures['native_normal'].inputs['Vector'].links[0].from_socket==textures['packed_material'].inputs['Vector'].links[0].from_socket
     assert textures['base_color'].inputs['Vector'].links[0].from_socket==textures['eye_coat_normal'].inputs['Vector'].links[0].from_socket
     assert textures['native_normal'].inputs['Vector'].links[0].from_socket!=textures['base_color'].inputs['Vector'].links[0].from_socket
 print('PASS',name,flush=True)
