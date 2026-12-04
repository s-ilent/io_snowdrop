"""Native graph associations, with explicit passthrough-group tracing."""
from dataclasses import dataclass
import struct
from .bv2 import Table, Record
from .graph_bindings import graph_nodes, connections
from .mmb24 import require


@dataclass(frozen=True)
class FacialInput:
    bone: str
    root: str
    component: str
    translate: tuple
    scale: tuple
    mirror: int


def constant(node):
    require(node.get('type')=='native:Constant','expected native constant')
    value=node.get('value')
    if node.get('valueType')=='float3':
        require(isinstance(value,Record) and value.tag==56,'invalid float3 constant')
        return struct.unpack('<3f',struct.pack('<3I',*value.words))
    return value


def incoming(graph,node,pin):
    matches=[e[:2] for e in connections(graph) if e[2:]==(node,pin)]
    require(len(matches)==1,'expected one incoming graph edge')
    return matches[0]


def input_constant(graph,node,pin):
    src,out=incoming(graph,node,pin)
    require(out==0,'unexpected constant output')
    return constant(graph_nodes(graph)[src])


def facial_input(graph,node,pin,depth=0):
    """Trace direct group passthroughs to a constant or mirrorable driver output.

    No guessed evaluation of unknown graph operators or transform spaces.
    """
    require(depth<64,'facial graph trace limit')
    ns=graph_nodes(graph);n=ns[node];kind=n.get('type')
    if kind=='native:Constant':
        require(pin==0,'unexpected constant output');return constant(n)
    if kind=='internal:Group':
        sub=n.get('graph');subnodes=graph_nodes(sub)
        outs=[i for i,v in subnodes.items() if v.get('type')=='internal:CompoundOutputs']
        require(len(outs)==1,'expected one group output node')
        src,port=incoming(sub,outs[0],pin)
        require(subnodes[src].get('type')=='internal:CompoundInputs','non-passthrough facial group')
        a,b=incoming(graph,node,port);return facial_input(graph,a,b,depth+1)
    require(kind=='internal:Compound' and n.get('name')=='blendshape_driver_mirrorable','unsupported facial source node')
    require(16275<=pin<=16283,'invalid facial driver output')
    selector,port=incoming(graph,node,101)
    require(port==16283 and ns[selector].get('name')=='skeleton_bone_selector_by_name','unexpected facial matrix source')
    return FacialInput(input_constant(graph,selector,104),input_constant(graph,selector,103),
                       ('tx','ty','tz','rx','ry','rz','sx','sy','sz')[16283-pin],
                       input_constant(graph,node,104),input_constant(graph,node,103),input_constant(graph,node,105))


def associations(root):
    """Collect native shape sources and explicit texture-pin assignments.

    Texture pins are kept as integers; channel/shader interpretation is separate.
    """
    shapes=[];materials=[]
    def walk(graph,path):
        require(len(path)<64,'graph nesting limit')
        ns=graph_nodes(graph);edges=connections(graph)
        for key,node in ns.items():
            kind=node.get('type')
            if kind=='prefab:BlendShapes':
                names=node.get('BlendShapeNames');require(isinstance(names,Table),'invalid blend names')
                for i,name in enumerate(names.array):
                    a,b=incoming(graph,key,1000+i)
                    shapes.append((path,key,node.get('ModelFile'),node.get('MeshName'),name,facial_input(graph,a,b)))
            if kind=='prefab:MeshSkinned' and node.get('ShaderFile'):
                pins=[]
                for a,b,c,d in edges:
                    if c!=key or a not in ns:continue
                    src=ns[a]
                    if src.get('type')=='native:Constant' and src.get('valueType')=='texture':
                        require(b==0,'unexpected texture constant output');pins.append((d,constant(src)))
                materials.append((path,key,node.get('ModelFile'),node.get('MeshName'),node.get('ShaderFile'),tuple(pins)))
            sub=node.get('graph')
            if isinstance(sub,Table) and sub.get('nodesById') is not None:walk(sub,(*path,key))
    walk(root,());return shapes,materials
