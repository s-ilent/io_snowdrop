"""Additional source-proven material expressions.

Only recognized connections and embedded function bodies are translated.
The adapter remains a Blender preview, not an implementation of engine BRDFs.
"""
import hashlib
from .bv2 import Table, TaggedFloat, Record, compact_float_candidate, typed_vector
from .graph_bindings import graph_nodes, connections
from .mmb24 import require

EMI_HASH = '42db6e1ecf27c2ea5e6556e938d7ea142cf3be0af64cf39675c6320ad8abc215'
SHEEN_HASH = '548329af3695a5eaaf2123ed7b46ebb0ee0f5d764d31f526af7e65a890991dcc'
WET_HASH = 'b23894bbfa237e06eab6e5f1dc26aae2c37e46cb880a6ecbb76b9832bb85d529'


def fingerprint(node):
    code = node.get('code')
    return hashlib.sha256(''.join(code.split()).encode()).hexdigest() if isinstance(code, str) else None


class Graph:
    def __init__(self, root, labels):
        self.root = root
        self.ns = graph_nodes(root)
        self.labels = labels
        self.edges = {}
        for a,b,c,d in connections(root):
            self.edges.setdefault((c,d), []).append((a,b))

    def src(self, i, p):
        rows = self.edges.get((i,p), [])
        require(len(rows) <= 1, 'ambiguous material extension input')
        return rows[0] if rows else None

    def unwrap(self, s):
        seen = set()
        while s and s not in seen and len(seen) < 64:
            seen.add(s)
            i,p = s
            n = self.ns[i]
            if p == 0 and n.get('type') == 'internal:Reroute':
                s = self.src(i,128)
            elif p == 0 and n.get('label') in ('Conversion/Implicit','Conversion/To HLSL'):
                s = self.src(i,1)
            else:
                return s
        return None

    def op(self,s,label):
        s = self.unwrap(s)
        return s[0] if s and s[1] == 0 and self.ns[s[0]].get('label') == label else None

    def name(self,s):
        s = self.unwrap(s)
        return self.labels.get(s[1]) if s and self.ns[s[0]].get('type') == 'native:ShaderInputs' else None

    def scalar(self,s):
        s = self.unwrap(s)
        if not s or s[1] != 0:
            return None
        n = self.ns[s[0]]
        v = n.get('value')
        return compact_float_candidate(v.word) if n.get('type') == 'native:Constant' and n.get('valueType') == 'float' and isinstance(v,TaggedFloat) else None

    def texture(self,s):
        s = self.unwrap(s)
        if not s:
            return None
        i,p = s
        n = self.ns[i]
        if n.get('name') == 'shd_texture sampler' and p in range(16278,16283):
            return self.name(self.src(i,101)), {16278:'RGB',16279:'A',16280:'B',16281:'G',16282:'R'}[p]
        if n.get('label') == 'Vector/Split4' and 0 <= p < 4:
            channel, t = 'RGBA'[p], self.unwrap(self.src(i,4))
        elif n.get('label') == 'Vector/Split31' and p == 0:
            channel, t = 'RGB', self.unwrap(self.src(i,2))
        else:
            return None
        if t and t[1] == 16283 and self.ns[t[0]].get('name') == 'shd_texture sampler':
            return self.name(self.src(t[0],101)), channel
        return None

    def metadata(self):
        outs = [i for i,n in self.ns.items() if n.get('type') == 'hlsl:ObjectResult2']
        if len(outs) != 1:
            return None
        rows = [i for i,n in self.ns.items() if n.get('name') == 'shd_metadata average result'
                and self.unwrap(self.src(outs[0],1007)) == (i,16283)]
        return rows[0] if len(rows) == 1 else None

    def local(self,i):
        n = self.ns[i]
        loc = self.root.get('locComp')
        row = loc.get(n.get('_compuid')) if isinstance(loc,Table) and n.get('type') == 'internal:LocalCompound' else None
        sub = row.get('graph') if isinstance(row,Table) else None
        return Graph(sub,{}) if isinstance(sub,Table) else None


def emission_route(g, metadata):
    """The observed EmiCalc function; optionally one additive fake-light term."""
    s = g.unwrap(g.src(metadata,112))
    add = g.op(s,'Arithmetic/Add')
    candidates = [s] if add is None else [g.unwrap(g.src(add,p)) for p in (1,2)]
    def matches(t):
        if not t or t[1] != 5:
            return False
        i = t[0]
        return (fingerprint(g.ns[i]) == EMI_HASH
                and g.texture(g.src(i,0)) == ('Emissive','RGB')
                and [g.name(g.src(i,p)) for p in range(1,5)] ==
                    ['Emi_Color','Emi_ColorMul','Emi_Intensity','Emi_UseTexture'])
    found = [t for t in candidates if matches(t)]
    if len(found) != 1:
        return None
    if add is not None:
        other = next(t for t in candidates if t != found[0])
        # Other contributions are not translated; preserve the exact remaining node.
        if other is None:
            return None
    out = next(i for i,n in g.ns.items() if n.get('type') == 'hlsl:ObjectResult2')
    connected = g.unwrap(g.src(out,1015)) == (metadata,16272)
    return {'mode':'emi_calc','texture':'Emissive','additional_term':add is not None,
            'connected_to_object_result':connected}


def hair_detail_route(g, metadata):
    """Recognize the exact hair roughness/min-reflection remap and wetness stage."""
    r = g.unwrap(g.src(metadata,103))
    s = g.unwrap(g.src(metadata,115))
    if not r or not s or r[0] != s[0] or (r[1],s[1]) != (16282,16280):
        return None
    i = r[0]
    local = g.local(i)
    if local is None or [g.name(g.src(i,p)) for p in (105,106)] != ['Wet','Wet_DisableEnvRain']:
        return None
    fns = [j for j,n in local.ns.items() if fingerprint(n) == WET_HASH]
    if len(fns) != 1:
        return None
    fn = fns[0]
    for pin,port in enumerate((101,102,103,105,106)):
        t = local.unwrap(local.src(fn,pin))
        if not t or t[1] != port or local.ns[t[0]].get('type') != 'internal:CompoundInputs':
            return None
    outs = [j for j,n in local.ns.items() if n.get('type') == 'internal:CompoundOutputs']
    if len(outs) != 1:
        return None
    for port,pin in ((16283,5),(16282,6),(16280,7)):
        avg = local.op(local.src(outs[0],port),'Shader/Metadata Average')
        if avg is None or local.unwrap(local.src(avg,1)) != (fn,pin):
            return None
    def span(s,name,outer):
        node = g.op(s,outer)
        if node is None:
            return None
        lerp = g.op(g.src(node,1),'Arithmetic/Lerp')
        if lerp is None or g.texture(g.src(lerp,3)) != ('Hair Maps UV1','G'):
            return None
        a = g.op(g.src(lerp,1),'Arithmetic/Subtract')
        b = g.op(g.src(lerp,2),'Arithmetic/Add')
        if a is None or b is None or g.name(g.src(a,1)) != name or g.name(g.src(b,1)) != name:
            return None
        x,y = g.scalar(g.src(a,2)),g.scalar(g.src(b,2))
        if x is None or y is None or x != y or not 0 <= x <= 1:
            return None
        return node,x
    rough = span(g.src(i,102),'Roughness','Arithmetic/Saturate')
    spec = span(g.src(i,103),'Specular','Arithmetic/Clamp')
    if not rough or not spec:
        return None
    low,high = (g.scalar(g.src(spec[0],p)) for p in (2,3))
    if low is None or high is None or not 0 <= low <= high <= 1:
        return None
    # The optional AO path is explicitly before wetness, on the root/tip color.
    color = g.unwrap(g.src(i,101))
    ao = None
    mul = g.op(color,'Arithmetic/Multiply')
    if mul is not None:
        smear = g.op(g.src(mul,2),'Vector/Smear')
        sat = g.op(g.src(smear,1),'Arithmetic/Saturate') if smear is not None else None
        add = g.op(g.src(sat,1),'Arithmetic/Add') if sat is not None else None
        if add is not None and g.texture(g.src(add,1)) == ('AO UV2','R'):
            bias = g.scalar(g.src(add,2))
            if bias is not None and 0 <= bias <= 1:
                ao = bias
    # Metadata color must consume the wetness output (possibly max with a floor).
    c = g.unwrap(g.src(metadata,102))
    max_node = g.op(c,'Comparison/Max')
    floor = None
    if max_node is not None:
        c = g.unwrap(g.src(max_node,1))
        limit = g.unwrap(g.src(max_node,2))
        if not limit or limit[1] != 0:
            return None
        n = g.ns[limit[0]]
        v = n.get('value')
        if n.get('type') != 'native:Constant' or n.get('valueType') != 'float3' or not isinstance(v,Record):
            return None
        floor = typed_vector('float3',v)
    if c != (i,16283):
        return None
    return {'channel':'G','roughness_span':rough[1],'reflection_span':spec[1],
            'reflection_bounds':[low,high],'ao_bias':ao,'color_floor':floor,'wetness':True}


def sheen_route(g,metadata):
    """Single-color/material sheen path, before optional general wetness."""
    s = g.unwrap(g.src(metadata,102))
    if s and s[1] == 16283 and g.ns[s[0]].get('type') == 'internal:Group':
        # Known wetness wrapper, only accept color passed to its color input.
        sub = g.ns[s[0]].get('graph')
        if not isinstance(sub,Table):
            return None
        code = [n.get('code') for n in graph_nodes(sub).values()]
        if not any(isinstance(c,str) and hashlib.sha256(''.join(c.split()).encode()).hexdigest() == 'f96afdad9828d837b905f45b3f6be35208acc5e4e0e262282c420488a202de5f' for c in code):
            return None
        s = g.unwrap(g.src(s[0],101))
    if not s or s[1] != 10 or fingerprint(g.ns[s[0]]) != SHEEN_HASH:
        return None
    i = s[0]
    if g.texture(g.src(i,2)) != ('Color','RGB') or g.texture(g.src(i,8)) != ('Material','B'):
        return None
    if [g.name(g.src(i,p)) for p in (3,4,5,6,7,9)] != ['Sheen_Color','Sheen_UseDiffuse','Sheen_DiffuseMultiplier','Sheen_Roughness','Sheen_Intensity','Sheen_Mask']:
        return None
    view = g.op(g.src(i,0),'Vector/Normalize')
    diff = g.op(g.src(view,1),'Arithmetic/Subtract') if view is not None else None
    if diff is None:
        return None
    a,b = (g.unwrap(g.src(diff,p)) for p in (1,2))
    if not a or not b or a[1] != 0 or b[1] != 0 or g.ns[a[0]].get('type') != 'hlsl:Constants_LODCameraPosition' or g.ns[b[0]].get('type') != 'hlsl:Generator_WSPos':
        return None
    normal = g.unwrap(g.src(i,1))
    if not normal or normal[1] != 16283 or g.ns[normal[0]].get('name') != 'shader/functions/tangent normal to world':
        return None
    unpack = g.unwrap(g.src(normal[0],101))
    if not unpack or unpack[1] != 1 or g.ns[unpack[0]].get('type') != 'hlsl:Function#snowdrop/coreshaders/nodes/shader/functions/unpack normal.h':
        return None
    sample = g.unwrap(g.src(unpack[0],0))
    if not sample or sample[1] != 16283 or g.ns[sample[0]].get('name') != 'shd_texture sampler' or g.name(g.src(sample[0],101)) != 'Normal':
        return None
    return {'mode':'view_color_blend','mask_texture':'Material','mask_channel':'B'}


def extension_routes(root, labels):
    g = Graph(root,labels)
    metadata = g.metadata()
    if metadata is None:
        return {}
    result = {}
    for key,fn in [('emission',emission_route),('hair_detail',hair_detail_route),('sheen',sheen_route)]:
        row = fn(g,metadata)
        if row is not None:
            result[key] = row
    return result


def hair_detail_sample(green,roughness,specular,route,wet=0.):
    """Reference scalar stages using traced parameters, zero environment rain."""
    sat = lambda x:min(1.,max(0.,x))
    t = 2*green-1
    r = sat(roughness+t*route['roughness_span'])*(1-.5*sat(wet))
    low,high = route['reflection_bounds']
    s = min(high,max(low,specular+t*route['reflection_span']))+.04*sat(wet)
    return r,s


def emission_sample(texture,color,multiplier,intensity,use_texture):
    return tuple(intensity*(t*(1+multiplier*(c-1)) if use_texture else c) for t,c in zip(texture,color))


def sheen_sample(base,color,dot,amount,intensity,mask=1.):
    f = intensity*mask*min(1.,max(0.,(dot-amount)/min(-amount,-.0001)))
    return tuple(a+(b-a)*f for a,b in zip(base,color))
