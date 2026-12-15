"""Opt-in eye POM preview. Fixed samples/noise; no engine depth or distance fade."""
import math
from .mmb24 import require

STEPS=12


class Nodes:
    """Build a labelled, self-contained frame without extra datablocks."""
    def __init__(self,tree,label):
        self.tree=tree
        self.frame=tree.nodes.new('NodeFrame');self.frame.label=label
        self.frame.location=(-1400,-1000);self.count=0

    def node(self,kind,label=''):
        n=self.tree.nodes.new(kind);n.parent=self.frame;n.label=label
        n.location=(220*(self.count%8),-180*(self.count//8));self.count+=1
        return n

    def connect(self,v,s):
        if isinstance(v,(int,float,tuple,list)):s.default_value=v
        else:self.tree.links.new(v,s)

    def m(self,op,a,b=0.,label=''):
        n=self.node('ShaderNodeMath',label);n.operation=op
        self.connect(a,n.inputs[0]);self.connect(b,n.inputs[1]);return n.outputs[0]

    def v(self,op,a,b=None):
        n=self.node('ShaderNodeVectorMath');n.operation=op;self.connect(a,n.inputs[0])
        if b is not None:self.connect(b,n.inputs['Scale'] if op=='SCALE' else n.inputs[1])
        return n.outputs['Value'] if op=='DOT_PRODUCT' else n.outputs['Vector']

    def xyz(self,x,y,z):
        n=self.node('ShaderNodeCombineXYZ')
        for v,s in zip((x,y,z),n.inputs):self.connect(v,s)
        return n.outputs[0]

    def height(self,uv,image):
        n=self.node('ShaderNodeTexImage','POM Height.R');n.image=image
        n.extension='REPEAT';n.interpolation='Linear';self.connect(uv,n.inputs['Vector'])
        split=self.node('ShaderNodeSeparateColor');self.connect(n.outputs['Color'],split.inputs[0])
        return split.outputs['Red']


def march(nodes,uv,ray,image,steps=STEPS):
    """First crossing on fixed ray, linear refinement, final height re-sample.

    Corresponds to eye_surface.parallax_sample with noise=1, no distance fade.
    `ray` is the full displacement in Blender UV, not a single step.
    """
    require(isinstance(steps,int) and 2<=steps<=32,'invalid eye preview sample count')
    m,v=nodes.m,nodes.v
    prev=m('SUBTRACT',1.,nodes.height(uv,image))
    alive=m('GREATER_THAN',prev,0.)
    hit=0.
    for i in range(1,steps+1):
        t=i/steps
        h=nodes.height(v('ADD',uv,v('SCALE',ray,t)),image)
        diff=m('SUBTRACT',1.-t,h)
        positive=m('GREATER_THAN',diff,0.)
        crossing=m('MULTIPLY',alive,m('SUBTRACT',1.,positive))
        frac=m('DIVIDE',prev,m('MAXIMUM',m('SUBTRACT',prev,diff),1e-8))
        frac=m('MINIMUM',m('MAXIMUM',frac,0.),1.)
        candidate=m('ADD',(i-1)/steps,m('MULTIPLY',frac,1./steps))
        hit=m('ADD',hit,m('MULTIPLY',crossing,candidate))
        alive=m('MULTIPLY',alive,positive);prev=diff
    displaced=v('ADD',uv,v('SCALE',ray,hit))
    return displaced,nodes.height(displaced,image)


def eye_parallax(tree,uv,image,combined_scale):
    """Build ray in the corrected, deformed tangent frame.

    Source->Blender V flip is already represented in the source tangent
    handedness. Use camera-facing vectors; reversing the complete view vector
    cancels in the component ratios. Suppress grazing/backface displacement.
    """
    if isinstance(combined_scale,(int,float)):
        require(math.isfinite(combined_scale) and combined_scale>0,'invalid eye parallax scale')
    n=Nodes(tree,'Eye parallax preview (12 steps; explicit environment scale)')
    m,v=n.m,n.v
    geometry=n.node('ShaderNodeNewGeometry');normal=geometry.outputs['Normal'];view=geometry.outputs['Incoming']
    tangent=n.node('ShaderNodeTangent');tangent.direction_type='UV_MAP';tangent.uv_map='UV0'
    tg=v('NORMALIZE',v('SUBTRACT',tangent.outputs['Tangent'],v('SCALE',normal,v('DOT_PRODUCT',normal,tangent.outputs['Tangent']))))
    correction=n.node('ShaderNodeAttribute');correction.attribute_name='snowdrop_tangent_correction'
    split=n.node('ShaderNodeSeparateXYZ');n.connect(correction.outputs['Vector'],split.inputs[0])
    c,s,p=(split.outputs[k] for k in ('X','Y','Z'))
    length=m('SQRT',m('MAXIMUM',m('ADD',m('MULTIPLY',c,c),m('MULTIPLY',s,s)),1e-12))
    c,s=m('DIVIDE',c,length),m('DIVIDE',s,length)
    sign=n.node('ShaderNodeAttribute');sign.attribute_name='snowdrop_bitangent_sign'
    bg=v('SCALE',v('CROSS_PRODUCT',normal,tg),m('MULTIPLY',m('SIGN',sign.outputs['Fac']),m('SIGN',p)))
    ts=v('ADD',v('SCALE',tg,c),v('SCALE',bg,s))
    bs=v('SCALE',v('ADD',v('SCALE',tg,m('MULTIPLY',s,-1.)),v('SCALE',bg,c)),m('SIGN',p))
    z=v('DOT_PRODUCT',view,normal)
    # No grazing singularity. The native engine's adaptive steps, noise,
    # distance fade, depth and shadow outputs are not simulated.
    if isinstance(combined_scale,(int,float)):
        scale=n.node('ShaderNodeValue','Combined parallax UV scale (preview)');scale.outputs[0].default_value=combined_scale
        scale=scale.outputs[0]
    else:scale=combined_scale
    denom=m('MAXIMUM',z,.05)
    factor=m('DIVIDE',m('MULTIPLY',scale,m('GREATER_THAN',z,.05)),denom)
    ray=n.xyz(m('MULTIPLY',v('DOT_PRODUCT',view,ts),m('MULTIPLY',factor,-1.)),
              m('MULTIPLY',v('DOT_PRODUCT',view,bs),factor),0.)
    return march(n,uv,ray,image)

def eye_parallax_group(tree,uv,image,combined_scale):
    """Expose the optional long ray march behind a readable editable group.

    The same node builder runs inside the group; no new approximation.
    The UV and scale remain editable at its outer interface. The source
    height image remains an ordinary image datablock in the internal nodes.
    """
    import bpy
    require(math.isfinite(combined_scale) and combined_scale>0,'invalid eye preview scale')
    group=bpy.data.node_groups.new('Snowdrop Eye Parallax | '+image.name,'ShaderNodeTree')
    group['snowdrop_generated_parallax']=True
    outer=None
    try:
        group.interface.new_socket(name='UV',in_out='INPUT',socket_type='NodeSocketVector')
        scale=group.interface.new_socket(name='Preview scale',in_out='INPUT',socket_type='NodeSocketFloat')
        scale.default_value=combined_scale;scale.min_value=0.;scale.max_value=100.
        group.interface.new_socket(name='Displaced UV',in_out='OUTPUT',socket_type='NodeSocketVector')
        group.interface.new_socket(name='Height',in_out='OUTPUT',socket_type='NodeSocketFloat')
        inputs=group.nodes.new('NodeGroupInput');outputs=group.nodes.new('NodeGroupOutput')
        hit,height=eye_parallax(group,inputs.outputs['UV'],image,inputs.outputs['Preview scale'])
        group.links.new(hit,outputs.inputs['Displaced UV']);group.links.new(height,outputs.inputs['Height'])
        frame=next(n for n in group.nodes if n.type=='FRAME')
        frame.location=(0,0)
        for i,n in enumerate(n for n in group.nodes if n.parent==frame):
            n.location=(290*(i%8),-440*(i//8))
            n.width=210
        inputs.location=(-350,0);outputs.location=(2500,0)
        outer=tree.nodes.new('ShaderNodeGroup');outer.node_tree=group
        outer.label='Eye parallax | 12-step source preview';outer.width=260
        if isinstance(uv,(tuple,list)):outer.inputs['UV'].default_value=uv
        else:tree.links.new(uv,outer.inputs['UV'])
        outer.inputs['Preview scale'].default_value=combined_scale
        return outer.outputs['Displaced UV'],outer.outputs['Height']
    except Exception:
        if outer is not None:tree.nodes.remove(outer)
        bpy.data.node_groups.remove(group)
        raise
