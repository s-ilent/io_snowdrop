import sys, math, json, tempfile, struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from mathutils import Vector
from io_snowdrop.blender_surface_extensions import apply_hair_detail, apply_sheen, Nodes
from io_snowdrop.surface_extensions import hair_detail_sample, sheen_sample
from io_snowdrop.hair_surface import wetness

bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES'
scene.cycles.samples=4
scene.cycles.use_denoising=False
scene.render.dither_intensity=0
scene.render.resolution_x=scene.render.resolution_y=8
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='OPEN_EXR'
scene.render.image_settings.color_depth='32'

bpy.ops.mesh.primitive_plane_add(size=100)
plane=bpy.context.object
bpy.ops.object.camera_add(location=(0,0,4))
camera=bpy.context.object; camera.data.type='ORTHO';camera.data.ortho_scale=.01;scene.camera=camera

def rec(vals,colors=None):
    rows=[{'name':k,'value_type':'float','value':float(v)} for k,v in vals.items()]
    for k,v in (colors or {}).items():
        rows.append({'name':k,'value_type':'float3','value':{'tag':56,'words':list(struct.unpack('<3I',struct.pack('<3f',*v)))}})
    return {'inputs':rows}

def material():
    mat=bpy.data.materials.new('test');mat.use_nodes=True
    plane.data.materials.clear();plane.data.materials.append(mat)
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    return mat,shader

def tex(mat,role,rgba):
    img=bpy.data.images.new(role,width=1,height=1,alpha=True,float_buffer=True)
    img.colorspace_settings.name='Non-Color';img.alpha_mode='CHANNEL_PACKED'
    img.pixels[:]=rgba;img.update()
    node=mat.node_tree.nodes.new('ShaderNodeTexImage');node.image=img;node.label=role
    uv=mat.node_tree.nodes.new('ShaderNodeUVMap')
    uv.uv_map='UVMap';mat.node_tree.links.new(uv.outputs['UV'],node.inputs['Vector'])
    return node

def render(mat,source,dot=1):
    camera.location=(4*math.sqrt(max(0,1-dot*dot)),0,4*dot)
    camera.rotation_euler=(-camera.location).to_track_quat('-Z','Y').to_euler()
    tree=mat.node_tree;em=tree.nodes.new('ShaderNodeEmission');tree.links.new(source,em.inputs['Color'])
    output=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    tree.links.new(em.outputs[0],output.inputs['Surface'])
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'a.exr';scene.render.filepath=str(p);bpy.ops.render.render(write_still=True)
        img=bpy.data.images.load(str(p),check_existing=False)
        got=tuple(img.pixels[(4*8+4)*4:(4*8+4)*4+3]);bpy.data.images.remove(img)
    return got

route={'channel':'G','roughness_span':.15,'reflection_span':.02,'reflection_bounds':[.02,.08],'ao_bias':.5,'color_floor':(.001,.001,.001),'wetness':True}
maxerr=0.
for idx,(green,rough,spec,wet,ao) in enumerate([(0.,.45,.08,0.,.1),(.5,.1,.02,0.,.7),(1.,.9,.07,.5,.2),(.2,.02,.03,1.,.0)]):
    mat,s=material();n=Nodes(mat.node_tree);base=(.6,.2,.08)
    s.inputs['Base Color'].default_value=(*base,1.)
    images={'native_hair':tex(mat,'native_hair',(.4,green,0,1)),'hair_ao':tex(mat,'hair_ao',(ao,0,0,1))}
    warnings=[]
    assert apply_hair_detail(mat,s,images,rec({'Roughness':rough,'Specular':spec,'Wet':wet}),route,warnings.append)
    assert not warnings,warnings
    ior=n.source(s.inputs['IOR']);f=n.math('DIVIDE',n.math('SUBTRACT',ior,1.),n.math('ADD',ior,1.))
    f=n.math('MULTIPLY',f,f)
    rgb=n.nodes.new('ShaderNodeCombineColor')
    n.set(n.source(s.inputs['Roughness']),rgb.inputs['Red']);n.set(f,rgb.inputs['Green'])
    actual=render(mat,rgb.outputs['Color']);expected=(*hair_detail_sample(green,rough,spec,route,wet),0.)
    err=max(abs(a-b) for a,b in zip(actual,expected));maxerr=max(maxerr,err)
    print('HAIR_SCALAR',idx,actual,expected,err,flush=True)
    assert err<2e-5,(actual,expected)
    actual=render(mat,n.source(s.inputs['Base Color']))
    expected=wetness(tuple(x*min(1,ao+.5) for x in base),rough,spec,wet,0)[0]
    expected=tuple(max(.001,x) for x in expected)
    err=max(abs(a-b) for a,b in zip(actual,expected));maxerr=max(maxerr,err)
    print('HAIR_COLOR',idx,actual,expected,err,flush=True)
    assert err<2e-5,(actual,expected)
for idx,(dot,mask,use_diffuse) in enumerate([(1.,1.,0),(.15,.4,0),(.3,.7,1),(.05,0.,0)]):
    mat,s=material();base=(.2,.1,.4);c=(.8,.7,.3);n=Nodes(mat.node_tree)
    images={'base_color':tex(mat,'base_color',(*base,1)),'packed_material':tex(mat,'packed_material',(0,0,mask,1))}
    n.set(images['base_color'].outputs['Color'],s.inputs['Base Color'])
    warn=[]
    assert apply_sheen(mat,s,images,rec({'Sheen_Roughness':.5,'Sheen_Intensity':.8,'Sheen_UseDiffuse':use_diffuse,'Sheen_DiffuseMultiplier':2.,'Sheen_Mask':1.},{'Sheen_Color':c}),warn.append)
    assert not warn,warn
    actual=render(mat,n.source(s.inputs['Base Color']),dot)
    expected=sheen_sample(base,tuple(min(1,2*x) for x in base) if use_diffuse else c,dot,.5,.8,mask)
    err=max(abs(a-b) for a,b in zip(actual,expected));maxerr=max(maxerr,err)
    print('SHEEN',idx,actual,expected,err,flush=True)
    assert err<2e-5,(actual,expected)
print('MATH_PASS',maxerr,flush=True)
