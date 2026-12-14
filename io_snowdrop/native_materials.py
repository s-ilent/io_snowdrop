"""Source graph material inputs and explicit, conservative import plans."""
import hashlib
import math
from pathlib import Path, PurePosixPath
import struct
from .bv2 import decode, Record, Special, Table
from .graph_bindings import graph_nodes, connections
from .mmb24 import require

FIELDS=('positions','triangles','normals','tangents','uv_layers','colors','weights','palette','morphs')
TEXTURES={'Color':'base_color','Normal':'native_normal','Material':'packed_material',
          'Hair Maps UV1':'native_hair','Direction Map UV1':'hair_direction',
          'AO UV2':'hair_ao','Height':'native_height'}


def source_value(value):
    if isinstance(value,Record):return {'tag':value.tag,'words':list(value.words)}
    if isinstance(value,Special):return {'special':value.index}
    if isinstance(value,Table):return {'array':[source_value(v) for v in value.array],
                                       'pairs':[[source_value(k),source_value(v)] for k,v in value.pairs]}
    return value


def shader_inputs(root):
    nodes=[n for n in graph_nodes(root).values() if n.get('type')=='native:ShaderInputs']
    require(len(nodes)==1,'expected one ShaderInputs node')
    pins=nodes[0].get('pins');require(isinstance(pins,Table) and not pins.pairs,'invalid shader input pins')
    result={}
    for p in pins.array:
        require(isinstance(p,Table),'invalid shader input declaration')
        i=p.get('id');name=p.get('name')
        require(isinstance(i,int) and not isinstance(i,bool) and i not in result
                and (name is None or isinstance(name,str)),'invalid shader input declaration')
        # An ID-only declaration is observed in native graphs. Keep its ID
        # and null label; never infer a material semantic for unnamed pins.
        result[i]=name
    return result


def material_records(root, shader_maps):
    """Record every incoming material pin, including unresolved graph links."""
    from .surface_routes import constant_fields, resolve_constant
    rows=[]
    def walk(graph,path,stack):
        require(len(path)<64,'graph nesting limit')
        ns=graph_nodes(graph);edges=connections(graph)
        for key,node in ns.items():
            shader=node.get('ShaderFile')
            if node.get('type')=='prefab:MeshSkinned' and shader:
                model=node.get('ModelFile');mesh=node.get('MeshName')
                require(isinstance(model,str) and isinstance(mesh,str) and shader in shader_maps,'missing native shader declaration')
                labels=shader_maps[shader];inputs=[];seen=set()
                for a,b,c,d in edges:
                    if c!=key:continue
                    require(d not in seen and a in ns,'ambiguous material input');seen.add(d)
                    src=ns[a];row=dict(pin=d,source_node=a,source_pin=b,source_type=src.get('type'))
                    if 9000<=d<10000:row['name']=labels.get(d-9000)
                    elif 10000<=d<11000:row['name']=labels.get(d-10000)
                    if src.get('type')=='native:Constant':
                        require(b==0,'unexpected native constant output')
                        row.update(constant_fields(src))
                    elif labels and row.get('name') in ('Alpha','SSS_PathDistance','Parallax','Iris_Normal_Intensity','Clearcoat_Normal_Intensity','Roughness','Specular'):
                        resolved=resolve_constant(stack,a,b)
                        if resolved is not None:row.update(resolved)
                    inputs.append(row)
                rows.append(dict(graph=list(path),node=key,model=model,mesh=mesh,shader=shader,inputs=inputs))
            sub=node.get('graph')
            if isinstance(sub,Table) and sub.get('nodesById') is not None:walk(sub,(*path,key),[*stack,(sub,key)])
    walk(root,(),[(root,None)]);return rows


def shader_paths(root):
    result=set()
    def walk(g,depth):
        require(depth<64,'graph nesting limit')
        for n in graph_nodes(g).values():
            if n.get('type')=='prefab:MeshSkinned' and n.get('ShaderFile'):result.add(n.get('ShaderFile'))
            sub=n.get('graph')
            if isinstance(sub,Table) and sub.get('nodesById') is not None:walk(sub,depth+1)
    walk(root,0);return sorted(result)


def pbr_channels(root, labels):
    """Trace observed dry PBR inputs; unknown operations remain unconverted."""
    ns=graph_nodes(root);edges=connections(root)
    def source(i,p):
        matches=[(a,b) for a,b,c,d in edges if (c,d)==(i,p)]
        return matches[0] if len(matches)==1 else None
    def follow(src,depth=0):
        if src is None or depth>64:return None
        i,p=src;n=ns[i];kind=n.get('type');label=n.get('label')
        if kind=='internal:Reroute':return follow(source(i,128),depth+1)
        if kind=='internal:TypeSelectByLabel' and label=='Conversion/Implicit':return follow(source(i,1),depth+1)
        if kind=='internal:SharedBuiltin' and n.get('reference')=='float:0':return 0.
        if kind=='internal:Group' and p==16282:
            ed=n.get('editorData')
            if isinstance(ed,Table) and ed.get('nodeName')=='shd_asset wetness':
                return follow(source(i,102),depth+1)
        if kind=='internal:TypeSelectByLabel' and label=='Vector/Split4' and 0<=p<4:
            sampler=source(i,4)
            if sampler is None:return None
            j,k=sampler
            if k!=16283 or ns[j].get('name')!='shd_texture sampler':return None
            inp=source(j,101)
            for _ in range(64):
                if inp is None:return None
                a,b=inp
                if ns[a].get('type')=='native:ShaderInputs':
                    return 'RGBA'[p] if labels.get(b)=='Material' else None
                if ns[a].get('type')!='internal:Reroute':return None
                inp=source(a,128)
        return None
    metadata=[i for i,n in ns.items() if n.get('name')=='shd_metadata average result']
    if len(metadata)!=1:return {}
    return {name:v for name,pin in [('roughness',103),('metallic',104)]
            if (v:=follow(source(metadata[0],pin))) is not None}


def load_materials(path, *, sources=None, diagnostics=None, resource_root=''):
    """Read source graphs first; unsupported conversion does not discard inputs."""
    from .source_documents import SourceDocuments
    from .mmb24 import FormatError
    sources=SourceDocuments() if sources is None else sources
    diagnostics=[] if diagnostics is None else diagnostics
    path=Path(path);doc=sources.read('visuals',path)
    require(doc is not None,'cannot decode selected visuals graph')
    root=doc.root;maps={};hashes={};channels={};eyes={};hair={};surfaces={}
    from .dependencies import local_resolver
    resolve=local_resolver(resource_root) if resource_root else None
    for shader in shader_paths(root):
        sidecar=PurePosixPath(shader).with_suffix('.mshadergraph')
        local=resolve(str(sidecar)) if resolve is not None else path.parent/sidecar.name
        if local is None:
            sources.entries[shader]={'path':None,'status':'missing','diagnostic':'not found at resource-root path '+str(sidecar)}
            sgdoc=None
        else:
            sgdoc=sources.read(shader,local)
        maps[shader]={};channels[shader]={};eyes[shader]=None;hair[shader]=None;surfaces[shader]={}
        hashes[shader]=sources.entries[shader].get('sha256')
        if sgdoc is None:
            diagnostics.append(shader+': '+sources.entries[shader]['status']);continue
        sg=sgdoc.root
        try:maps[shader]=shader_inputs(sg)
        except FormatError as exc:
            diagnostics.append(shader+': '+str(exc));continue
        from .eye_surface import eye_routes
        from .hair_surface import hair_routes
        from .surface_routes import surface_routes
        from .surface_extensions import extension_routes
        for label,fn,target in [('dry PBR',pbr_channels,channels),('eye',eye_routes,eyes),('hair',hair_routes,hair),('surface',surface_routes,surfaces)]:
            try:target[shader]=fn(sg,maps[shader])
            except FormatError as exc:diagnostics.append(shader+' '+label+': '+str(exc))
        try:surfaces[shader].update(extension_routes(sg,maps[shader]))
        except FormatError as exc:diagnostics.append(shader+' surface extension: '+str(exc))
    rows=material_records(root,maps)
    for row in rows:
        row['visuals_sha256']=sources.entries['visuals']['sha256'];row['shadergraph_sha256']=hashes[row['shader']]
        row['dry_pbr_channels']=channels[row['shader']]
        row['surface_routes']=surfaces[row['shader']]
        if eyes[row['shader']] is not None:row['eye_surface']=eyes[row['shader']]
        if hair[row['shader']] is not None:row['hair_surface']=hair[row['shader']]
    return rows


def roles_for(record):
    roles={'native_material':record}
    for pin in record['inputs']:
        if pin.get('value_type')=='texture':
            require(isinstance(pin['value'],str),'invalid texture resource')
            role=TEXTURES.get(pin.get('name'),f"source_texture_{pin['pin']}")
            require(role not in roles,'duplicate native texture role');roles[role]=pin['value']
        if pin.get('name') in ('Hair Color Root','Hair Color Tip') and pin.get('value_type')=='float3':
            v=pin['value'];require(v['tag']==56 and len(v['words'])==3,'invalid hair color')
            color=struct.unpack('<3f',struct.pack('<3I',*v['words']))
            require(all(math.isfinite(x) and x>=0 for x in color),'invalid hair color')
            roles['hair_root' if pin['name']=='Hair Color Root' else 'hair_tip']=list(color)+[1.]
    if 'hair_surface' in record:
        from .hair_surface import float2_pin, blender_uv_transform
        tiling=float2_pin(record,'Tiling');offset=float2_pin(record,'Offset')
        if tiling is not None and offset is not None:
            roles['hair_uv_transform']=blender_uv_transform(tiling,offset)
    return roles


def native_mapping(decoded, records, mapping=None):
    """Use exact selected model basename+section; share only proven duplicates.

    The graph is explicitly selected by the user. Source paths are preserved;
    flattened local model names must be unique, never resolved by mesh name alone.
    """
    result=dict(mapping or {});targets={};entries=[(p,m) for p,_,_,meshes in decoded for m in meshes]
    names=[p.name for p,_,_,_ in decoded];require(len(names)==len(set(names)),'ambiguous selected model basename')
    for r in records:
        key=(PurePosixPath(r['model']).name,r['mesh'])
        require(key not in targets,'ambiguous native material target '+str(key));targets[key]=roles_for(r)
    direct={(p.name,m.name):targets[p.name,m.name] for p,m in entries if (p.name,m.name) in targets}
    require(bool(direct),'selected graph has no matching model sections')
    for p,m in entries:
        key=(p.name,m.name);dest=p.stem+':'+m.name
        if key in direct:result[dest]=direct[key];continue
        copies=[direct[q.name,n.name] for q,n in entries if q!=p and (q.name,n.name) in direct and n.name==m.name
                and n.metadata['lod']==m.metadata['lod'] and all(getattr(n,k)==getattr(m,k) for k in FIELDS)]
        if copies:
            require(all(r==copies[0] for r in copies),'conflicting duplicate native materials');result[dest]=copies[0]
        elif dest not in result:result[dest]=result.get(m.name,{})
    return result


def load_facial(path, *, document=None):
    """Retain every shape pin; unsupported graph operators are explicit."""
    from dataclasses import asdict
    from .graph_bindings import blend_bindings
    from .native_bindings import FacialInput, facial_input
    from .mmb24 import FormatError
    root=(document if document is not None else decode(Path(path).read_bytes())).root;rows=[]
    for binding in blend_bindings(root):
        graph=root
        for i in binding.graph:graph=graph_nodes(graph)[i].get('graph')
        for i,name in enumerate(binding.names):
            pin=1000+i;edges=[e for e in binding.incoming if e[3]==pin]
            row=dict(model=binding.model,mesh=binding.mesh,shape=name,graph=list(binding.graph),node=binding.node,pin=pin,edges=edges)
            try:
                require(len(edges)==1,'missing or ambiguous shape source')
                v=facial_input(graph,*edges[0][:2]);row['source']=asdict(v) if isinstance(v,FacialInput) else source_value(v)
            except FormatError as exc:row['unresolved']=str(exc)
            rows.append(row)
    return rows


def facial_mapping(decoded, records, mapping):
    """Bind shape inputs independently of material conversion or shader presence."""
    result={k:dict(v) for k,v in mapping.items()};targets={}
    for row in records:
        key=PurePosixPath(row['model']).name,row['mesh']
        targets.setdefault(key,[]).append(row)
    entries=[(p,m) for p,_,_,ms in decoded for m in ms]
    names=[p.name for p,_,_,_ in decoded];require(len(names)==len(set(names)),'ambiguous selected model basename')
    for p,m in entries:
        rows=targets.get((p.name,m.name))
        if rows is None:
            candidates=[targets[q.name,n.name] for q,n in entries if q!=p and (q.name,n.name) in targets and n.name==m.name and n.metadata['lod']==m.metadata['lod'] and all(getattr(n,k)==getattr(m,k) for k in FIELDS)]
            if candidates:
                require(all(c==candidates[0] for c in candidates),'conflicting duplicate facial bindings');rows=candidates[0]
        if rows is not None:
            dest=p.stem+':'+m.name
            result.setdefault(dest,dict(result.get(m.name,{})))['source_facial_bindings']=rows
    return result
