"""Bounded source trace of candidate mesh-visibility connections.

The trace never executes a graph or interprets reserved BV2 bool values.
Only exact, uniquely connected reroutes are followed.
"""
from .bv2 import Table, Special

PROP='character_prop_visibility_by_skeleton'


def terminal(nodes, incoming, node, pin, limit=64):
    route=[];seen=set()
    for _ in range(limit):
        links=[(a,p) for a,p,q in incoming.get(node,()) if q==pin]
        if not links:return {'kind':'unconnected','route':route}
        if len(links)!=1:return {'kind':'ambiguous','route':route,'links':links}
        a,p=links[0]
        if (a,p) in seen:return {'kind':'cycle','route':route}
        seen.add((a,p))
        src=nodes.get(a)
        if src is None:return {'kind':'missing_source','route':route,'node':a,'pin':p}
        typ=src.get('type');name=src.get('name');label=src.get('label')
        row={'node':a,'pin':p,'type':typ if isinstance(typ,str) else None,
             'name':name if isinstance(name,str) else None,'label':label if isinstance(label,str) else None}
        route.append(row)
        if typ=='internal:Reroute' and p==0:
            node,pin=a,128
            continue
        result={'kind':'expression','route':route}
        if typ=='native:Constant' and p==0:
            v=src.get('value');vt=src.get('valueType')
            if vt=='bool' and isinstance(v,Special):
                result.update(kind='literal_bool',token=v.index)
            elif vt=='string' and isinstance(v,str):
                result.update(kind='literal_string',value=v)
        elif typ in ('internal:CompoundInputs','prefab:GraphObjectInputs'):
            pins=src.get('pins')
            matches=[x.get('name') for x in pins.array if isinstance(x,Table)
                     and x.get('id')==p] if isinstance(pins,Table) else []
            if len(matches)==1 and isinstance(matches[0],str):
                result.update(kind='declared_input',input_name=matches[0])
        elif typ=='internal:Compound' and name==PROP and p==16283:
            result['kind']='skeleton_prop'
        return result
    return {'kind':'limit','route':route}


def trace_visibility(nodes,incoming,node):
    result=terminal(nodes,incoming,node,0)
    if result['kind']=='skeleton_prop':
        owner=result['route'][-1]['node']
        result['allow']=terminal(nodes,incoming,owner,101)
        result['bone']=terminal(nodes,incoming,owner,103)
        result['skeleton']=terminal(nodes,incoming,owner,104)
    return result
