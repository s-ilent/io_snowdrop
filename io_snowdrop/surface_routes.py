"""Trace bounded native surface routes, without executing arbitrary graphs."""
import math
from .bv2 import Table, Record, TaggedFloat, TaggedInt, compact_float_candidate, scalar_literal
from .graph_bindings import graph_nodes, connections
from .mmb24 import require


def constant_fields(node):
    kind=node.get('valueType');value=node.get('value')
    from .native_materials import source_value
    row={'value_type':kind,'value':source_value(value)}
    if kind=='float' and isinstance(value,(TaggedFloat,TaggedInt)):
        row.update(scalar_word=value.word,scalar_candidate=scalar_literal(value))
        if isinstance(value,TaggedInt):row['scalar_storage_mode']=value.mode
    return row


def parameter(record,name):
    """Explicit literal/default only; retain the original legacy value separately."""
    rows=[p for p in record['inputs'] if p.get('name')==name]
    if len(rows)!=1:return None
    row=rows[0]
    if row.get('value_type')!='float':return None
    value=row.get('scalar_candidate',row.get('value'))
    # Untyped synthetic integers lack storage provenance except zero.
    if isinstance(value,int) and value!=0:return None
    return float(value) if isinstance(value,(int,float)) and math.isfinite(value) else None


def resolve_constant(stack,node,pin,seen=None):
    """Follow only literal, reroute, and connected/default compound inputs.

    stack is [(graph, parent_group_id), ...], root first. A compound input
    connected to an unsupported operator must not fall back to its default.
    """
    seen=set() if seen is None else seen
    if len(seen)>=64:return None
    graph,parent=stack[-1];ns=graph_nodes(graph);n=ns.get(node)
    if n is None:return None
    key=(id(graph),node,pin)
    if key in seen:return None
    seen=seen|{key}
    def follow(g,dst,p,chain):
        rows=[(a,b) for a,b,c,d in connections(g) if (c,d)==(dst,p)]
        if len(rows)!=1:return None
        return resolve_constant(chain,*rows[0],seen)
    kind=n.get('type')
    if kind=='native:Constant' and pin==0:
        return dict(constant_fields(n),resolved_node=node)
    if kind=='internal:Reroute' and pin==0:
        return follow(graph,node,128,stack)
    if kind!='internal:CompoundInputs':return None
    if parent is not None:
        pg=stack[-2][0]
        edges=[(a,b) for a,b,c,d in connections(pg) if (c,d)==(parent,pin)]
        if edges:return resolve_constant(stack[:-1],*edges[0],seen) if len(edges)==1 else None
    defaults=n.get('defaults')
    if not isinstance(defaults,Table):return None
    outs=[i for i,v in graph_nodes(defaults).items() if v.get('type')=='internal:CompoundDefaults']
    if len(outs)!=1:return None
    result=follow(defaults,outs[0],pin,[(defaults,None)])
    if result is not None:result['compound_default']=True
    return result


def surface_routes(root,labels):
    """Recognize precise opacity and SSS path expressions at ObjectResult2.

    Unknown routes do not gain a heuristic alpha or SSS connection.
    """
    ns=graph_nodes(root);edges=connections(root)
    out=[i for i,n in ns.items() if n.get('type')=='hlsl:ObjectResult2']
    if len(out)!=1:return {}
    out=out[0]
    def source(i,p):
        rows=[(a,b) for a,b,c,d in edges if (c,d)==(i,p)]
        require(len(rows)<=1,'ambiguous surface route')
        return rows[0] if rows else None
    def unwrap(s):
        for _ in range(64):
            if s is None:return None
            i,p=s;n=ns[i]
            if p==0 and n.get('type')=='internal:Reroute':s=source(i,128)
            elif p==0 and n.get('label')=='Conversion/Implicit':s=source(i,1)
            else:return s
        require(False,'surface reroute limit')
    def name(s):
        s=unwrap(s)
        if s is None:return None
        i,p=s
        return labels.get(p) if ns[i].get('type')=='native:ShaderInputs' else None
    def op(s,label):
        s=unwrap(s)
        return s[0] if s and s[1]==0 and ns[s[0]].get('label')==label else None
    def texture(s):
        s=unwrap(s)
        if not s:return None
        i,p=s;n=ns[i]
        if n.get('name')=='shd_texture sampler' and p in range(16279,16283):
            return name(source(i,101)), 'ABGR'[p-16279]
        if n.get('label')=='Vector/Split4' and 0<=p<=3:
            src=unwrap(source(i,4));channel='RGBA'[p]
        elif n.get('label')=='Vector/Split31' and p==1:
            src=unwrap(source(i,2));channel='A'
        else:return None
        if src and src[1]==16283 and ns[src[0]].get('name')=='shd_texture sampler':
            return name(source(src[0],101)),channel
        return None
    def scalar(s):
        s=unwrap(s)
        if not s or s[1]!=0:return None
        n=ns[s[0]]
        if n.get('type')!='native:Constant' or n.get('valueType')!='float':return None
        v=n.get('value')
        return scalar_literal(v)
    def alpha_product(s):
        s=unwrap(s)
        if name(s)=='Alpha':return {'texture':None}
        mul=op(s,'Arithmetic/Multiply')
        if mul is None:return None
        a,b=source(mul,1),source(mul,2)
        if name(b)=='Alpha':a,b=b,a
        if name(a)!='Alpha':return None
        sat=op(b,'Arithmetic/Saturate')
        tex=texture(source(sat,1) if sat is not None else b)
        if tex in (('Color','A'),('Hair Maps UV1','A')):return {'texture':tex[0],'channel':'A'}
        return None
    def group_chain(s,ops,leaf):
        """Verify one exact small group output through labelled unary nodes."""
        s=unwrap(s)
        if not s or s[1]!=16283:return False
        sub=ns[s[0]].get('graph')
        if not isinstance(sub,Table):return False
        local=graph_nodes(sub);links=connections(sub)
        outputs=[i for i,n in local.items() if n.get('type')=='internal:CompoundOutputs']
        if len(outputs)!=1:return False
        def src(i,p):
            rows=[(a,b) for a,b,c,d in links if (c,d)==(i,p)]
            return rows[0] if len(rows)==1 else None
        at=src(outputs[0],16283)
        for label in ops:
            if not at or at[1]!=0 or local[at[0]].get('label')!=label:return False
            at=src(at[0],1)
        return leaf(local,src,at)

    def fresnel_route(s):
        mul=op(s,'Arithmetic/Multiply')
        if mul is None:return None
        x,y=source(mul,1),source(mul,2)
        if name(x)=='Alpha':x,y=y,x
        if name(y)!='Alpha':return None
        sat=op(x,'Arithmetic/Saturate')
        lerp=op(source(sat,1),'Arithmetic/Lerp') if sat is not None else None
        if lerp is None or name(source(lerp,1))!='Fresnel_InOpacity' or name(source(lerp,2))!='Fresnel_OutOpacity':return None
        smooth=op(source(lerp,3),'Arithmetic/Smoothstep')
        if smooth is None:return None
        edge=op(source(smooth,1),'Arithmetic/One Minus');one=unwrap(source(smooth,2))
        if edge is None or name(source(edge,1))!='Fresnel_Amount' or not one or ns[one[0]].get('reference')!='float:1':return None
        angle=unwrap(source(smooth,3))
        def dot(local,src,at):
            if not at or at[1]!=0 or local[at[0]].get('label')!='Vector/Dot':return False
            for pin,expected in ((1,102),(2,101)):
                val=src(at[0],pin)
                if not val or val[1]!=expected or local[val[0]].get('type')!='internal:CompoundInputs':return False
            return True
        if not group_chain(angle,('Arithmetic/One Minus','Arithmetic/Saturate'),dot):return None
        view=source(angle[0],101);normal=unwrap(source(angle[0],102))
        def camera(local,src,at):
            if not at or at[1]!=0 or local[at[0]].get('label')!='Arithmetic/Subtract':return False
            a,b=src(at[0],1),src(at[0],2)
            return bool(a and b and a[1]==b[1]==0 and local[a[0]].get('type')=='hlsl:Constants_LODCameraPosition' and local[b[0]].get('type')=='hlsl:Generator_WSPos')
        if not group_chain(view,('Vector/Normalize',),camera):return None
        if not normal or normal[1]!=16283 or ns[normal[0]].get('name')!='shader/functions/tangent normal to world':return None
        const=unwrap(source(normal[0],101))
        if not const or const[1]!=0:return None
        node=ns[const[0]];val=node.get('value')
        if node.get('type')!='native:Constant' or node.get('valueType')!='float3' or not isinstance(val,Record) or (val.tag,val.words)!=(64,(0,0,1)):return None
        return {'mode':'fresnel','texture':None,'amount':'Fresnel_Amount','inner':'Fresnel_InOpacity','outer':'Fresnel_OutOpacity'}

    result={}
    a=unwrap(source(out,1))
    if a:
        n=ns[a[0]]
        if n.get('name')=='shd_interleaved dither' and a[1]==16283:
            r=alpha_product(source(a[0],101))
            if r is not None:result['opacity']=dict(r,mode='dither')
        elif n.get('type')=='internal:Group' and isinstance(n.get('graph'),Table):
            sub=graph_nodes(n.get('graph'))
            code=[x.get('code') for x in sub.values() if x.get('type')=='hlsl:Function']
            if any(isinstance(x,str) and 'aFinalAlpha = aAlpha*aTextureAlpha' in x for x in code):
                if name(source(a[0],101))=='Alpha' and texture(source(a[0],103))==('Hair Maps UV1','A'):
                    result['opacity']={'texture':'Hair Maps UV1','channel':'A','mode':'overlap_dither'}
        else:
            fresnel=fresnel_route(a)
            if fresnel is not None:result['opacity']=fresnel
            r=alpha_product(a)
            if r is not None:result['opacity']=dict(r,mode='continuous')
            else:
                mul=op(a,'Arithmetic/Multiply')
                if mul is not None:
                    aa,bb=unwrap(source(mul,1)),unwrap(source(mul,2))
                    if aa and ns[aa[0]].get('name')=='shd_interleaved dither' and name(source(aa[0],101))=='Alpha' and texture(bb)==('Hair Maps UV1','A'):
                        result['opacity']={'texture':'Hair Maps UV1','channel':'A','mode':'dither_then_alpha'}
    # SSS: exact named scalar x material A x step(material R, literal).
    outer=op(source(out,1018),'Arithmetic/Multiply')
    if outer is not None:
        inner=op(source(outer,1),'Arithmetic/Multiply');step=op(source(outer,2),'Arithmetic/Step')
        if inner is not None and step is not None and name(source(inner,1))=='SSS_PathDistance' and texture(source(inner,2))==('Material','A') and texture(source(step,1))==('Material','R'):
            threshold=scalar(source(step,2))
            if threshold is not None and 0<=threshold<=1:
                result['sss']={'distance':'SSS_PathDistance','units':'mm','thickness':'A','metalness':'R','threshold':threshold}
    trans=unwrap(source(out,1012))
    if trans and trans[1]==16275 and ns[trans[0]].get('name')=='shd_metadata average result':
        sat=op(source(trans[0],110),'Arithmetic/Saturate')
        add=op(source(sat,1),'Arithmetic/Add') if sat is not None else None
        if add is not None:
            inv=op(source(add,1),'Arithmetic/One Minus');smooth=op(source(add,2),'Arithmetic/Smoothstep')
            if inv is not None and smooth is not None and texture(source(inv,1))==('Material','A'):
                dot=op(source(smooth,3),'Vector/Dot')
                sun=unwrap(source(dot,2)) if dot is not None else None
                lower,upper=scalar(source(smooth,1)),scalar(source(smooth,2))
                if sun and ns[sun[0]].get('type')=='hlsl:Function#snowdrop/coreshaders/nodes/shader/constants/to sun direction.h' and lower is not None and upper is not None and lower<upper:
                    result['transmission_opacity']={'texture':'Material','channel':'A','mode':'sun_dependent','smoothstep':[lower,upper]}
    return result
