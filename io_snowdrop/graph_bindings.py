"""Inspect native graph model/mesh and blend-shape pin associations; no execution."""
from dataclasses import dataclass
from .bv2 import Table, Record, Special
from .mmb24 import require


@dataclass(frozen=True)
class BlendBinding:
    graph: tuple
    node: int
    model: str
    mesh: str
    names: tuple
    incoming: tuple


def graph_nodes(graph):
    nodes=graph.get('nodesById')
    require(isinstance(nodes,Table),'invalid graph nodesById')
    result={}
    # The array portion of the native table uses zero-based node IDs.
    for key,node in (*enumerate(nodes.array),*nodes.pairs):
        require(isinstance(key,int) and key not in result,'invalid graph node key')
        if isinstance(node,Special):continue
        require(isinstance(node,Table),'invalid graph node');result[key]=node
    states=graph.get('sharedStates'); by_id=graph.get('sharedStatesById')
    if by_id is not None:
        require(isinstance(by_id,Table),'invalid shared states')
        seen=set()
        for key,index in (*enumerate(by_id.array),*by_id.pairs):
            require(isinstance(key,int) and key not in seen,'invalid shared state mapping');seen.add(key)
            if isinstance(index,Special) and index.index==0:continue
            require(key not in result,'invalid shared state mapping')
            if isinstance(index,str):
                result[key]=Table((),(('type','internal:SharedBuiltin'),('reference',index)))
                continue
            require(isinstance(states,Table) and isinstance(index,int) and 0<=index<len(states.array),'invalid shared state index')
            require(isinstance(states.array[index],Table),'invalid shared state node')
            result[key]=states.array[index]
    return result


def connections(graph):
    edges=graph.get('connectionsById')
    require(isinstance(edges,Table) and not edges.pairs,'invalid graph connectionsById')
    require(all(isinstance(e,Record) and e.tag==48 and len(e.words)==4 for e in edges.array),'invalid graph connection record')
    return tuple(e.words for e in edges.array)


def blend_bindings(root, *, max_depth=64):
    """Collect explicit mesh targets and incoming pin connections in nested groups.

    Pin 1000+i is the observed ordered shape slot. Incoming entries are retained
    as raw (source node, source pin, destination node, destination pin) tuples.
    Do not infer driver equations or source-pin names from an absent compound.
    """
    result=[]
    def walk(graph,path):
        require(len(path)<=max_depth,'graph nesting limit')
        nodes=graph_nodes(graph);edges=connections(graph)
        for key,node in nodes.items():
            if node.get('type')=='prefab:BlendShapes':
                names=node.get('BlendShapeNames');model=node.get('ModelFile');mesh=node.get('MeshName')
                require(isinstance(names,Table) and not names.pairs and all(isinstance(x,str) for x in names.array),'invalid BlendShapeNames')
                require(isinstance(model,str) and isinstance(mesh,str),'invalid blend target')
                result.append(BlendBinding(path,key,model,mesh,names.array,tuple(e for e in edges if e[2]==key)))
            nested=node.get('graph')
            if isinstance(nested,Table) and nested.get('nodesById') is not None:walk(nested,(*path,key))
    walk(root,());return tuple(result)
