"""Observed hair material routes and independently usable surface stages.

Unknown scalar literal semantics are not silently converted into shader values.
"""
import math
import struct
from .bv2 import Table, Record, TaggedInt, scalar_literal
from .graph_bindings import graph_nodes, connections
from .mmb24 import require


def hair_routes(root, labels):
    """Trace hair UVs, directional tangent and local histogram compound topology."""
    if not {'Hair Maps UV1','Direction Map UV1','Root-to-Tip BC'} <= set(labels.values()):
        return None
    ns=graph_nodes(root);edges=connections(root)
    def source(i,p):
        rows=[(a,b) for a,b,c,d in edges if (c,d)==(i,p)]
        require(len(rows)==1,'missing or ambiguous hair graph input')
        return rows[0]
    def node(kind, label=None):
        ids=[i for i,n in ns.items() if n.get('type')==kind and (label is None or n.get('label')==label)]
        require(len(ids)==1,'ambiguous hair graph node '+kind);return ids[0]
    def inp(s,name):
        return ns[s[0]].get('type')=='native:ShaderInputs' and labels.get(s[1])==name
    samplers={}
    for i,n in ns.items():
        if n.get('name')!='shd_texture sampler':continue
        a,b=source(i,101)
        if ns[a].get('type')=='native:ShaderInputs':
            name=labels.get(b);require(name not in samplers,'duplicate hair sampler');samplers[name]=i
    require({'Hair Maps UV1','Direction Map UV1'}<=samplers.keys(),'missing hair samplers')
    maps=samplers['Hair Maps UV1'];direction=samplers['Direction Map UV1']
    uv=source(maps,102);require(uv==source(direction,102),'hair sampler UV mismatch')
    add=uv[0];require(uv[1]==0 and ns[add].get('label')=='Arithmetic/Add' and inp(source(add,2),'Offset'),'unrecognized hair offset')
    mul,port=source(add,1);require(port==0 and ns[mul].get('label')=='Arithmetic/Multiply' and inp(source(mul,2),'Tiling'),'unrecognized hair tiling')
    u,p=source(mul,1);require(p==0 and ns[u].get('type')=='hlsl:Generator_UV0','unrecognized hair UV set')
    ao=samplers.get('AO UV2')
    if ao is not None:
        u,p=source(ao,102);require(p==0 and ns[u].get('type')=='hlsl:Generator_UV1','unrecognized hair AO UV')
    unpack=node('hlsl:Function#snowdrop/coreshaders/nodes/shader/functions/unpack normal.h')
    require(source(unpack,0)==(direction,16283),'unrecognized hair direction input')
    split=node('internal:TypeSelectByLabel','Vector/Split3')
    target=[i for i,n in ns.items() if n.get('name')=='shader/functions/tangent normal to world']
    require(len(target)==1,'ambiguous hair tangent transform')
    combine,port=source(target[0],101)
    require(port==0 and ns[combine].get('label')=='Vector/Combine3','unrecognized hair tangent combine')
    require(source(split,3)==(unpack,1) and source(combine,1)==(split,0) and source(combine,2)==(split,1),'unrecognized hair tangent components')
    zero,p=source(combine,3);z,p2=source(zero,1)
    require(p==p2==0 and ns[zero].get('label')=='Conversion/Implicit' and ns[z].get('reference')=='float:0','hair tangent Z not zero')
    target=[i for i,n in ns.items() if n.get('name')=='shader/functions/tangent normal to world']
    require(len(target)==1 and source(target[0],101)==(combine,0),'unrecognized hair tangent transform')
    bc=[i for i,n in ns.items() if n.get('type')=='internal:LocalCompound' and isinstance(n.get('editorData'),Table) and n.get('editorData').get('nodeName')=='BC to Histogram Scan']
    hist=[i for i,n in ns.items() if n.get('type')=='internal:LocalCompound' and isinstance(n.get('editorData'),Table) and n.get('editorData').get('nodeName')=='simple_histogram']
    require(len(bc)==len(hist)==1 and inp(source(bc[0],101),'Root-to-Tip BC'),'unrecognized hair histogram')
    require(source(hist[0],101)==(bc[0],16283) and source(hist[0],102)==(bc[0],16282) and source(hist[0],103)==(maps,16282),'unrecognized hair histogram inputs')
    # Keep the actual local graph and recognize the precise histogram route.
    local=root.get('locComp');require(isinstance(local,Table),'missing hair local compounds')
    from .native_materials import source_value
    compounds=[]; definitions=[]
    for i in (bc[0],hist[0]):
        uid=ns[i].get('_compuid');c=local.get(uid)
        require(isinstance(uid,Record) and isinstance(c,Table),'missing local compound definition')
        compounds.append(dict(node=i,uid=source_value(uid),definition=source_value(c)))
        definitions.append(c.get('graph'))
    histogram_route=histogram_expression(*definitions)
    # Verify the histogram really feeds the root-to-tip color interpolation.
    if histogram_route is not None:
        lerps=[i for i,n in ns.items() if n.get('label')=='Arithmetic/Lerp']
        def incoming(i,p):
            rows=[(a,b) for a,b,c,d in edges if (c,d)==(i,p)]
            return rows[0] if len(rows)==1 else None
        def matches(i):
            a,b,c=(incoming(i,p) for p in (1,2,3))
            return bool(a and b and c and inp(a,'Hair Color Root') and inp(b,'Hair Color Tip')
                        and c[1]==0 and ns[c[0]].get('label')=='Vector/Smear'
                        and incoming(c[0],1)==(hist[0],16283))
        if sum(matches(i) for i in lerps)!=1:histogram_route=None
    return dict(uv_set=0,tiling='Tiling',offset='Offset',ao_uv_set=1 if ao is not None else None,
                strand_direction=dict(texture='Direction Map UV1',channels='AG',z=0,world_node=target[0]),
                root_to_tip=dict(texture='Hair Maps UV1',channel='R',parameter='Root-to-Tip BC',compounds=compounds,histogram=histogram_route))


def histogram_expression(bc, hist):
    """Match the complete two-compound arithmetic, retaining the literal atom.

    The pattern is intentionally narrow: no arbitrary graph execution or
    inferred constants from a compound name alone.
    """
    from .mmb24 import FormatError
    def graph(g):
        ns=graph_nodes(g); edges=connections(g)
        def src(i,p):
            rows=[(a,b) for a,b,c,d in edges if (c,d)==(i,p)]
            require(len(rows)==1,'histogram input mismatch')
            return rows[0]
        def only(kind):
            ids=[i for i,n in ns.items() if n.get('type')==kind]
            require(len(ids)==1,'histogram compound IO mismatch')
            return ids[0]
        def op(s,label):
            require(s[1]==0 and ns[s[0]].get('label')==label,'histogram operator mismatch')
            return s[0]
        return ns,src,only,op
    try:
        ns,src,only,op=graph(bc)
        i=only('internal:CompoundInputs');o=only('internal:CompoundOutputs')
        sat=op(src(o,16283),'Arithmetic/Saturate')
        mx=op(src(o,16282),'Comparison/Max')
        sp=src(sat,1);require(sp[1]==0 and ns[sp[0]].get('label')=='Vector/Split2','histogram BC split mismatch')
        require(src(mx,1)==(sp[0],1) and src(sp[0],2)==(i,101),'histogram BC parameter mismatch')
        cv=op(src(mx,2),'Conversion/Implicit');z=src(cv,1)
        require(z[1]==0 and ns[z[0]].get('reference')=='float:0','histogram contrast floor mismatch')
        ns,src,only,op=graph(hist)
        i=only('internal:CompoundInputs');o=only('internal:CompoundOutputs')
        outer=op(src(o,16283),'Arithmetic/Saturate')
        add=op(src(outer,1),'Arithmetic/Add')
        require(src(add,2)==(i,101),'histogram outer position mismatch')
        mul=op(src(add,1),'Arithmetic/Multiply')
        require(src(mul,2)==(i,102),'histogram contrast mismatch')
        bias_add=op(src(mul,1),'Arithmetic/Add')
        pos_add=op(src(bias_add,1),'Arithmetic/Add')
        require(src(pos_add,2)==(i,101),'histogram position mismatch')
        sat=op(src(pos_add,1),'Arithmetic/Saturate')
        require(src(sat,1)==(i,103),'histogram texture mismatch')
        cv=op(src(bias_add,2),'Conversion/Implicit')
        c,port=src(cv,1);node=ns[c];v=node.get('value')
        require(port==0 and node.get('type')=='native:Constant' and node.get('valueType')=='float'
                and isinstance(v,TaggedInt),'histogram bias encoding mismatch')
        bias=scalar_literal(v)
        require(bias is not None,'unresolved histogram bias')
        return dict(bias=bias,word=v.word,storage_mode=v.mode)
    except (FormatError,AttributeError,KeyError):
        return None


def float2_pin(record,name):
    """Read a literal float2; dynamic and unresolved input links stay None."""
    matches=[p for p in record['inputs'] if p.get('name')==name]
    require(len(matches)<=1,'duplicate hair parameter '+name)
    if not matches or matches[0].get('value_type') is None:return None
    row=matches[0];v=row.get('value')
    require(row.get('value_type')=='float2' and isinstance(v,dict) and v.get('tag')==72 and len(v.get('words',()))==2,'invalid hair float2')
    xy=struct.unpack('<2f',struct.pack('<2I',*v['words']))
    require(all(map(math.isfinite,xy)),'nonfinite hair parameter');return xy


def blender_uv_transform(tiling,offset):
    """Conjugate source UV transform by V inversion: F(T(F(uv)))."""
    require(len(tiling)==len(offset)==2 and all(map(math.isfinite,(*tiling,*offset))),'invalid hair UV transform')
    return tuple(tiling),(offset[0],1-tiling[1]-offset[1])


def tangent_direction(rgba, *, blender_uv=False):
    """AG channels are a strand tangent in the surface plane, not a normal.

    Preserve magnitude and zero directions: normalization is a consumer choice.
    """
    from .material_channels import unpack_normal_and_ao
    (x,y,_),_=unpack_normal_and_ao(rgba)
    return x,-y if blender_uv else y,0.


def histogram(root_to_tip, position, contrast, bias):
    """Observed local arithmetic; bias comes from the traced source literal."""
    require(all(map(math.isfinite,(root_to_tip,position,contrast,bias))),'invalid histogram input')
    sat=lambda x:min(1.,max(0.,x))
    position=sat(position);contrast=max(0.,contrast)
    return sat((sat(root_to_tip)+position+bias)*contrast+position)


def wetness(color,roughness,min_reflection,wet,rain,disable_rain=False):
    """Reference HairApplyWetness stage; rain and material inputs are explicit."""
    require(len(color)==3 and all(map(math.isfinite,(*color,roughness,min_reflection,wet,rain))),'invalid hair wetness input')
    w=min(1.,max(0.,wet+(0. if disable_rain else 2*rain)))
    luminance=sum(a*b for a,b in zip(color,(.2126,.7152,.0722)))
    saturated=tuple(luminance+1.1*(c-luminance) for c in color)
    return tuple(c+(s*.6-c)*w for c,s in zip(color,saturated)),roughness*(1-.5*w),min_reflection+.04*w
