"""Blender node adapters for the additional traced material expressions."""
from .surface_routes import parameter
from .mmb24 import FormatError
from .bv2 import Record, typed_vector


def color_parameter(record,name):
    rows = [p for p in record['inputs'] if p.get('name') == name]
    if len(rows) != 1 or rows[0].get('value_type') != 'float3':
        return None
    v = rows[0].get('value')
    if not isinstance(v,dict) or 'tag' not in v or 'words' not in v:
        return None
    try:
        c = typed_vector('float3',Record(v['tag'],tuple(v['words'])))
        return c if all(x >= 0 for x in c) else None
    except FormatError:
        return None


class Nodes:
    def __init__(self,tree):
        self.nodes,self.links = tree.nodes,tree.links

    def set(self,v,s):
        if isinstance(v,(float,int,tuple,list)):
            s.default_value = v
        else:
            self.links.new(v,s)

    def math(self,op,a,b=0.,label=''):
        n=self.nodes.new('ShaderNodeMath')
        n.operation=op
        n.label=label
        self.set(a,n.inputs[0])
        self.set(b,n.inputs[1])
        return n.outputs[0]

    def vector(self,op,a,b,label=''):
        n=self.nodes.new('ShaderNodeVectorMath')
        n.operation=op
        n.label=label
        self.set(a,n.inputs[0])
        self.set(b,n.inputs['Scale'] if op=='SCALE' else n.inputs[1])
        return n.outputs['Value' if op=='DOT_PRODUCT' else 'Vector']

    def channel(self,image,channel):
        n=self.nodes.new('ShaderNodeSeparateColor')
        self.links.new(image.outputs['Color'],n.inputs['Color'])
        return n.outputs[channel]

    def sat(self,x):
        return self.math('MINIMUM',self.math('MAXIMUM',x,0.),1.)

    def mix(self,a,b,t,label):
        # Vector arithmetic avoids clamping an authored blend weight or HDR RGB.
        return self.vector('ADD',a,self.vector('SCALE',self.vector('SUBTRACT',b,a),t),label)

    @staticmethod
    def source(socket):
        return socket.links[0].from_socket if socket.is_linked else tuple(socket.default_value)[:3] if socket.type in ('RGBA','VECTOR') else socket.default_value


def apply_hair_histogram(mat,shader,images,record,warn):
    """Replace direct root-tip preview only for the verified histogram route."""
    from .hair_surface import float2_pin
    route=record.get('hair_surface',{}).get('root_to_tip',{}).get('histogram')
    image=images.get('native_hair')
    if route is None or image is None:
        warn('root-to-tip histogram route or hair map unavailable; direct blend preview')
        return None
    try:bc=float2_pin(record,'Root-to-Tip BC')
    except FormatError:bc=None
    base=shader.inputs['Base Color']
    mix=base.links[0].from_node if base.is_linked else None
    if bc is None or mix is None or mix.type!='MIX_RGB' or mix.blend_type!='MIX':
        warn('root-to-tip histogram parameters or color blend unavailable; direct blend preview')
        return None
    position=min(1.,max(0.,bc[0]));contrast=max(0.,bc[1])
    n=Nodes(mat.node_tree)
    red=n.sat(n.channel(image,'Red'))
    factor=n.sat(n.math('ADD',n.math('MULTIPLY',n.math('ADD',n.math('ADD',red,position),route['bias']),contrast),position))
    n.set(factor,mix.inputs[0])
    mat['snowdrop_hair_histogram_bias']=route['bias']
    mat['snowdrop_hair_preview']='Source root/tip histogram and alpha; Marschner lighting remains approximate'
    return 'source root-to-tip histogram using storage-aware signed bias'


def apply_hair_detail(mat,shader,images,record,route,warn):
    """Dry source-map variation, explicit material wetness, no guessed rain."""
    image=images.get('native_hair')
    rough,spec,wet=(parameter(record,k) for k in ('Roughness','Specular','Wet'))
    if image is None or rough is None or spec is None:
        warn('hair detail texture or source scalars unavailable')
        return None
    n=Nodes(mat.node_tree)
    if wet is None:
        wet=0.
        warn('dynamic hair Wet; dry preview')
    wet=min(1.,max(0.,wet))
    signed=n.math('SUBTRACT',n.math('MULTIPLY',n.channel(image,'Green'),2.),1.)
    roughness=n.sat(n.math('ADD',rough,n.math('MULTIPLY',signed,route['roughness_span'])))
    roughness=n.math('MULTIPLY',roughness,1-.5*wet,'Source hair map roughness')
    reflect=n.math('ADD',spec,n.math('MULTIPLY',signed,route['reflection_span']))
    lo,hi=route['reflection_bounds']
    reflect=n.math('ADD',n.math('MINIMUM',n.math('MAXIMUM',reflect,lo),hi),.04*wet,'Source hair minimum reflection')
    n.set(roughness,shader.inputs['Roughness'])
    # Approximate the source minimum reflectance as dielectric normal-incidence
    # F0. Do not claim the Principled lobe is the source Marschner BRDF.
    root=n.math('SQRT',reflect)
    ior=n.math('DIVIDE',n.math('ADD',1.,root),n.math('SUBTRACT',1.,root),'F0 to preview IOR')
    n.set(ior,shader.inputs['IOR'])
    shader.inputs['Specular IOR Level'].default_value=.5
    color=n.source(shader.inputs['Base Color'])
    ao_bias=route.get('ao_bias')
    if ao_bias is not None:
        ao=images.get('hair_ao')
        if ao is not None and ao.inputs['Vector'].is_linked:
            color=n.vector('SCALE',color,n.sat(n.math('ADD',n.channel(ao,'Red'),ao_bias)),'Source hair AO')
        else:
            warn('source hair AO texture/UV unavailable')
    if wet>0:
        lum=n.vector('DOT_PRODUCT',color,(.2126,.7152,.0722))
        # Scalar socket to vector broadcasts the scalar to all three channels.
        sat_color=n.mix(lum,color,1.1,'Hair wetness saturation')
        color=n.mix(color,n.vector('SCALE',sat_color,.6),wet,'Hair wetness color')
    floor=route.get('color_floor')
    if floor is not None:
        color=n.vector('MAXIMUM',color,tuple(floor),'Source hair color floor')
    if ao_bias is not None or wet>0 or floor is not None:
        n.set(color,shader.inputs['Base Color'])
    mat['snowdrop_hair_wetness_preview']=wet
    mat['snowdrop_hair_reflection_preview']='Source minimum reflection mapped to dielectric F0; approximate BRDF'
    return 'source G-map roughness/min-reflection, AO when routed, literal wetness with zero environment rain; approximate dielectric F0'


def apply_sheen(mat,shader,images,record,warn):
    """Source view-color blend, not Principled cloth sheen."""
    amount,intensity,use_diffuse,multiplier,use_mask=(parameter(record,k) for k in
        ('Sheen_Roughness','Sheen_Intensity','Sheen_UseDiffuse','Sheen_DiffuseMultiplier','Sheen_Mask'))
    if intensity == 0:
        return 'source sheen disabled'
    if any(x is None for x in (amount,intensity,use_diffuse,use_mask)) or intensity < 0 or not 0<=amount<=1:
        warn('dynamic/unresolved sheen parameters')
        return None
    if not shader.inputs['Base Color'].is_linked:
        warn('sheen base color unavailable')
        return None
    if use_mask>0 and 'packed_material' not in images:
        warn('sheen mask texture unavailable')
        return None
    color=color_parameter(record,'Sheen_Color')
    if use_diffuse>0 and (multiplier is None or multiplier<0):
        warn('unresolved sheen diffuse multiplier')
        return None
    if use_diffuse<=0 and color is None:
        warn('unresolved sheen color')
        return None
    n=Nodes(mat.node_tree)
    base=n.source(shader.inputs['Base Color'])
    if use_diffuse>0:
        c=n.vector('SCALE',base,multiplier)
        color=n.vector('MINIMUM',n.vector('MAXIMUM',c,(0.,0.,0.)),(1.,1.,1.))
    geom=n.nodes.new('ShaderNodeNewGeometry')
    normal=shader.inputs['Normal'].links[0].from_socket if shader.inputs['Normal'].is_linked else geom.outputs['Normal']
    dot=n.vector('DOT_PRODUCT',geom.outputs['Incoming'],normal)
    angle=n.sat(n.math('DIVIDE',n.math('SUBTRACT',dot,amount),min(-amount,-.0001)))
    factor=n.math('MULTIPLY',angle,intensity)
    if use_mask>0:
        factor=n.math('MULTIPLY',factor,n.channel(images['packed_material'],'Blue'))
    n.set(n.mix(base,color,factor,'Source view-angle sheen blend'),shader.inputs['Base Color'])
    mat['snowdrop_sheen_preview']='Source color blend, camera ray instead of LOD camera; general character wetness not reconstructed'
    return 'source view-angle sheen and optional Material.B mask; no general wetness or LOD-camera parity'
