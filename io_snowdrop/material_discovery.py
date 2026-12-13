"""Discover native material graphs by their explicit model/mesh targets.

File names narrow archive discovery, never establish a material assignment.
No graph execution; conflicting target definitions require an explicit override.
"""
from pathlib import Path, PurePosixPath
from .bv2 import Table, decode
from .graph_bindings import graph_nodes
from .native_materials import load_materials, roles_for
from .source_documents import SourceDocuments
from .mmb24 import FormatError, require
from .assembly import FIELDS

GRAPH_SUFFIXES={'.mcompoundnode','.mgraphobject'}
MAX_GRAPHS=4096
MAX_BYTES=64*1024**2


def inferred_root(paths):
    """Recognize an extracted resource tree, otherwise use a local character folder."""
    roots=[]
    for p in map(Path,paths):
        p=p.resolve()
        native=next((a.parent for a in p.parents if a.name.casefold() in
                     ('steambot','snowdroprepos')),None)
        roots.append(native or (p.parent.parent if p.parent.name.casefold() in
                                ('rig','models','meshes') else p.parent))
    return roots[0] if roots and all(r==roots[0] for r in roots) else None


def graph_targets(root):
    """Collect explicit material targets without interpreting shader pins."""
    out=[]
    def visit(g,depth):
        require(depth<=64,'graph nesting limit')
        for node in graph_nodes(g).values():
            model=node.get('ModelFile');mesh=node.get('MeshName')
            if node.get('type')=='prefab:MeshSkinned' and isinstance(model,str) and isinstance(mesh,str) and node.get('ShaderFile'):
                out.append((model,mesh))
            sub=node.get('graph')
            if isinstance(sub,Table) and sub.get('nodesById') is not None:visit(sub,depth+1)
    visit(root,0)
    return out


def local_candidates(paths,root=None):
    # A native cache has two known graph directories. For flattened exports,
    # only inspect the selected character folder(s), not the whole drive.
    roots=set()
    if root is not None:
        root=Path(root).resolve()
        native=[root/'steambot/nodes/compounds',root/'steambot/graph objects/gear']
        roots.update(p for p in native if p.is_dir())
        if not roots:roots.add(root)
    for p in map(Path,paths):
        d=p.resolve().parent
        if d.name.casefold() in ('rig','models','meshes'):d=d.parent
        if root is None or d.is_relative_to(root):roots.add(d)
    result=set()
    for d in sorted(roots):
        for candidate in d.rglob('*'):
            if candidate.suffix.casefold() not in GRAPH_SUFFIXES:continue
            resolved=candidate.resolve()
            if resolved.is_relative_to(d) and resolved.is_file():
                result.add(resolved)
                require(len(result)<=MAX_GRAPHS,'Material graph discovery limit reached; choose a graph explicitly')
    return sorted(result)


def resolve_materials(decoded, *, root=None, graph_paths=None, mapping=None, diagnostics=None):
    """Return material mapping, all used graph snapshots and per-target provenance.

    If a native relative model path is available, require it, not a basename.
    Flattened input is accepted only when the model identity is unambiguous.
    Multiple graph records for one target are not resolved by filename ranking.
    """
    diagnostics=[] if diagnostics is None else diagnostics
    result=dict(mapping or {})
    paths=[Path(p).resolve() for p,_,_,_ in decoded]
    require(len({p.name.casefold() for p in paths})==len(paths),'ambiguous selected model basename')
    entries={(p.name.casefold(),m.name):(p,m) for p,(_,_,_,meshes) in zip(paths,decoded) for m in meshes}
    root=Path(root).resolve() if root else inferred_root(paths)
    try:
        candidates=local_candidates(paths,root) if graph_paths is None else sorted({Path(p).resolve() for p in graph_paths})
        require(len(candidates)<=MAX_GRAPHS,'Material graph discovery limit reached')
    except (FormatError,OSError) as exc:
        diagnostics.append('Automatic materials: '+str(exc))
        return result,{},{}
    matches={}; snapshots={}; provenance={}; used=0; complete=True
    for graph in candidates:
        if graph.suffix.casefold() not in GRAPH_SUFFIXES:continue
        try:
            size=graph.stat().st_size
            if size>MAX_BYTES-used:
                diagnostics.append('Automatic materials: graph byte budget exceeded; choose a graph explicitly')
                complete=False;break
            raw=graph.read_bytes();used+=len(raw)
            if not any(p.name.lower().encode('utf-8') in raw.lower() for p in paths):continue
            potential=graph_targets(decode(raw).root)
            selected=[]
            for model,mesh in potential:
                key=(PurePosixPath(model).name.casefold(),mesh)
                if key not in entries:continue
                p,_=entries[key]
                # Full native resource identities take precedence when known.
                rel=p.relative_to(root).as_posix() if root and p.is_relative_to(root) else ''
                if rel.startswith(('steambot/','snowdroprepos/')) and rel.casefold()!=model.casefold():continue
                selected.append((model,mesh))
            if not selected:continue
            # Use exact sidecar paths for native trees, adjacent sidecars for flattened exports.
            native_root=root if root and (root/'steambot').is_dir() else ''
            sources=SourceDocuments()
            rows=load_materials(graph,sources=sources,diagnostics=diagnostics,resource_root=native_root)
            snapshots[str(graph)]=sources.snapshot()
            for row in rows:
                if (row['model'],row['mesh']) not in selected:continue
                key=(PurePosixPath(row['model']).name.casefold(),row['mesh'])
                try:roles=roles_for(row)
                except FormatError as exc:
                    diagnostics.append(f"{graph.name}: {row['mesh']}: {exc}")
                    matches.setdefault(key,[]).append((graph,row,None));continue
                matches.setdefault(key,[]).append((graph,row,roles))
        except (FormatError,OSError) as exc:
            diagnostics.append(f'Automatic materials: {graph.name}: {exc}')
            complete=False
    for key,(p,m) in entries.items():
        candidates=matches.get(key,[])
        dest=p.stem+':'+m.name
        if not candidates or not complete:continue
        # Only identical records are redundant; retain provenance for all.
        first=candidates[0][2]
        if first is None or any(roles!=first for _,_,roles in candidates):
            diagnostics.append(f'{dest}: conflicting native material targets; select a graph explicitly')
            continue
        result[dest]=first
        provenance[dest]=[{'graph':str(g),'model':row['model'],'node':row['node']} for g,row,_ in candidates]
    # Preserve the existing duplicate-section behaviour only after proving
    # equality of all geometry, attributes, skinning and morph data.
    direct=dict(provenance)
    for key,(p,m) in entries.items():
        dest=p.stem+':'+m.name
        if dest in result or matches.get(key) or not complete:continue
        copies=[]
        for q,n in entries.values():
            other=q.stem+':'+n.name
            if q!=p and n.name==m.name and other in direct and n.metadata['lod']==m.metadata['lod'] and n.metadata.get('mesh_flag',0)==m.metadata.get('mesh_flag',0) and all(getattr(m,k)==getattr(n,k) for k in FIELDS):
                copies.append(other)
        if copies and all(result[x]==result[copies[0]] for x in copies):
            result[dest]=result[copies[0]]
            provenance[dest]=[dict(row,duplicate_of=copies[0]) for row in direct[copies[0]]]
        elif copies:diagnostics.append(f'{dest}: conflicting duplicate native materials')
    if not provenance:
        diagnostics.append('Automatic materials: no unambiguous native model/mesh material targets; import matching visuals/gear graphs and shader sidecars or select an override')
    return result,snapshots,provenance
