"""Trace the observed eye shader and evaluate its POM intersection stage.

All environment parameters are explicit; this is not a Blender shader or a
claim that the engine's lighting, filtering, depth or shadow paths are ported.
"""
import math
import struct
from .graph_bindings import graph_nodes, connections
from .mmb24 import require


def bc1_transparency(blocks):
    """Count BC1 three-color blocks and actually selected transparent texels."""
    require(len(blocks)>0 and len(blocks)%8==0,'invalid BC1 block data')
    three=transparent=0
    for c0,c1,indices in struct.iter_unpack('<HHI',blocks):
        if c0<=c1:
            three+=1
            transparent+=sum((indices>>(2*i)&3)==3 for i in range(16))
    return three,transparent


def eye_routes(root, labels):
    """Recover the observed parallax, texture-sampling and height-mask routes.

    Return None when no POM node is present. Unknown variants are explicit;
    neither absence of a route nor a default UV is inferred from a filename.
    """
    nodes=graph_nodes(root);edges=connections(root)
    pom=[i for i,n in nodes.items() if n.get('type')=='hlsl:Function#snowdrop/coreshaders/nodes/shader/functions/parallax mapping.h']
    if not pom or not any(n.get('type')=='hlsl:Function' and 'return aHeight<1.0 ? 1.0 : 0.0;' in (n.get('code') or '') for n in nodes.values()):return None
    require(len(pom)==1,'ambiguous parallax function')
    i=pom[0]
    def source(node,pin):
        matches=[(a,b) for a,b,c,d in edges if (c,d)==(node,pin)]
        require(len(matches)<=1,'ambiguous shader connection')
        return matches[0] if matches else None
    def unwrap(src):
        for _ in range(64):
            if src is None:return None
            a,b=src
            if nodes[a].get('type')!='internal:Reroute':return src
            src=source(a,128)
        require(False,'shader reroute limit')
    def input_name(src):
        src=unwrap(src)
        if src is None:return None
        a,b=src
        return labels.get(b) if nodes[a].get('type')=='native:ShaderInputs' else None
    uv=unwrap(source(i,0));height=unwrap(source(i,1));scale=input_name(source(i,2))
    require(uv is not None and nodes[uv[0]].get('type')=='hlsl:Generator_UV0','unsupported POM input UV')
    require(height is not None and nodes[height[0]].get('type')=='hlsl:Sampler2D_v2','unsupported height sampler')
    require(input_name(source(height[0],1))=='Height' and scale=='Parallax','unexpected POM inputs')
    samplers=[]
    for j,n in nodes.items():
        if n.get('name')!='shd_texture sampler':continue
        name=input_name(source(j,101));uv_src=unwrap(source(j,102))
        mode='sampler_default' if uv_src is None else 'parallax' if uv_src==(i,4) else 'UV0' if uv_src==uv else 'other'
        samplers.append(dict(node=j,texture=name,coordinates=mode))
    masks=[j for j,n in nodes.items() if n.get('type')=='hlsl:Function' and 'return aHeight<1.0 ? 1.0 : 0.0;' in (n.get('code') or '') and unwrap(source(j,0))==(i,5)]
    require(len(masks)==1,'unrecognized eye height mask')
    return dict(node=i,height='Height',height_channel='R',scale=scale,uv='UV0',
                displaced_output=4,height_output=5,mask_node=masks[0],mask='height<1',samplers=samplers)


def eye_mask(height):
    require(math.isfinite(height) and 0<=height<=1,'invalid eye height')
    return float(height<1.)


def parallax_sample(uv, sample_height, camera_to_vertex, *, scale, distance,
                    max_distance, samples, noise=1., enabled=True):
    """Reference POM UV and height, from the observed Snowdrop shader.

    camera_to_vertex is the source tangent-space vector before the shader's
    X sign reversal. scale is environment scale times material Parallax;
    samples is the already evaluated grazing-angle-dependent sample count.
    Texture filtering/LOD belongs to the caller. No depth or shadow output.
    """
    require(len(uv)==2 and len(camera_to_vertex)==3 and all(map(math.isfinite,(*uv,*camera_to_vertex,scale,distance,max_distance,samples,noise))), 'invalid parallax arguments')
    require(distance>=0 and max_distance>=0 and 1<=samples<=1024 and 0<=noise<=1,'invalid parallax settings')
    if not enabled:return tuple(uv),1.
    def read(p):
        h=float(sample_height(p));require(math.isfinite(h) and 0<=h<=1,'invalid height sample');return h
    uv=tuple(uv);initial=read(uv)
    if distance>max_distance or initial>=1:return uv,initial
    x,y,z=camera_to_vertex
    require(abs(z)>1e-12,'undefined grazing parallax direction')
    ray=(-x*scale/z,y*scale/z);step=1./samples
    h=1.;last_h=h;last_sample=initial
    pos=tuple(v+d*step*noise for v,d in zip(uv,ray));h-=step*noise;value=read(pos)
    for _ in range(math.ceil(samples)+2):
        if value>=h:break
        last_h,last_sample=h,value;h-=step;pos=tuple(v+d*step for v,d in zip(pos,ray));value=read(pos)
    else:require(False,'parallax intersection not found')
    last_diff=last_h-last_sample;curr_diff=h-value;denom=last_diff-curr_diff
    offset=1.-(h*last_diff-last_h*curr_diff)/denom if denom else 0.
    hit=tuple(v+d*offset for v,d in zip(uv,ray));height=read(hit)
    fade=min(1.,max(0.,max_distance-distance))
    return tuple(a+(b-a)*fade for a,b in zip(uv,hit)),initial+(height-initial)*fade
