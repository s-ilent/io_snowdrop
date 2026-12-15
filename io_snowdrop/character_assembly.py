"""Source-backed model assembly candidates, not a graph runtime.

A MeshSkinned target proves a model reference, not simultaneous visibility.
Never union independent visuals or infer a relationship from dictionary strings.
"""
from pathlib import PurePosixPath
from .bv2 import Table
from .dependencies import resource_path
from .graph_bindings import graph_nodes, connections
from .mmb24 import require

GRAPH_EXTS={'.mcompoundnode','.mgraphobject'}
MAX_TARGETS=8192
MAX_CHOICES=256


def inspect_targets(root):
    """Capture actual mesh nodes and incoming connections, including nested groups."""
    result=[]
    def visit(g,path):
        require(len(path)<=64,'assembly graph nesting limit')
        nodes=graph_nodes(g);edges=connections(g)
        incoming={}
        for a,p,b,q in edges:
            incoming.setdefault(b,[]).append((a,p,q))
        for key,node in nodes.items():
            kind=node.get('type')
            if kind in ('prefab:MeshSkinned','prefab:MeshStatic','prefab:Mesh'):
                model=node.get('ModelFile');mesh=node.get('MeshName')
                if isinstance(model,str) and resource_path(model) and PurePosixPath(model).suffix.lower()=='.mmb':
                    require(len(result)<MAX_TARGETS,'assembly target limit')
                    result.append({'model':model,'mesh':mesh if isinstance(mesh,str) else '',
                        'graph':list(path),'node':key,'type':kind,
                        'incoming':[{'node':a,'pin':p,'target_pin':q,
                                     'type':nodes[a].get('type') if a in nodes else None}
                                    for a,p,q in incoming.get(key,())],
                        'visibility_fields':[str(k) for k,_ in node.pairs
                                             if isinstance(k,str) and ('visib' in k.casefold() or 'enable' in k.casefold())]})
            sub=node.get('graph')
            if isinstance(sub,Table) and sub.get('nodesById') is not None:
                visit(sub,(*path,key))
    visit(root,())
    return result


def canonical_paths(plan):
    out={}
    for row in plan['rows']:
        out[row['path']]=row['path']
        for key in row.get('requested',[]):out[key]=row['path']
    return out


def conventional_family(models):
    """Only a policy for safe default review; never a source of membership."""
    paths=[PurePosixPath(p) for p in models]
    if len(paths)<=1:return bool(paths)
    if len({p.parent for p in paths})!=1:return False
    stems={p.stem.casefold() for p in paths}
    return any(stems.issubset({p,p+'_hair',p+'_clothes'}) for p in stems)


def candidates_for(plan, *, group=(), gears=()):
    """Return separate per-graph choices or the explicit costume gear collection.

    Do not combine graphs based on overlap, and don't turn an incomplete gear
    collection into a complete one. A multi-model non-conventional choice is
    review-only until visibility semantics are known.
    """
    canonical=canonical_paths(plan)
    rows={r['path']:r for r in plan['rows']}
    group={canonical.get(p,p) for p in group}
    evidence=plan.get('assembly_graphs',{})
    gear_paths=list(dict.fromkeys(canonical.get(p,p) for p in gears))
    choices=[]
    def make(graphs,records,label,kind):
        models=list(dict.fromkeys(canonical.get(t['model'],t['model']) for t in records))
        if not models:return
        missing=[p for p in models if rows.get(p,{}).get('status')!='ready']
        # All mesh graph membership is explicit, but source visibility is not
        # evaluated. More than one model outside a conventional body/hair/
        # clothes family must be reviewed explicitly.
        conditional=not conventional_family(models) or any(t['visibility_fields'] for t in records)
        choices.append({'id':len(choices),'label':label,'kind':kind,
                        'graphs':graphs,'models':models,'targets':records,
                        'missing_models':missing,'review_required':conditional,
                        'visibility':'not evaluated'})
    if gear_paths:
        # The costume file, not graph filename similarity, establishes which
        # gear graphs belong to this outfit. No arbitrary dependency graph.
        if all(p in evidence for p in gear_paths):
            records=[dict(t,source_graph=p) for p in gear_paths for t in evidence[p]]
            make(gear_paths,records,'Selected costume gear collection','costume')
        return choices
    for graph,targets in sorted(evidence.items()):
        models={canonical.get(t['model'],t['model']) for t in targets}
        if not models.intersection(group):continue
        # Out-of-group references remain visible in the review choice, but
        # never preselect an unrelated accessory by basename.
        make([graph],[dict(t,source_graph=graph) for t in targets],
             PurePosixPath(graph).stem,'graph')
        if len(choices)>=MAX_CHOICES:break
    return choices


def default_choice(choices, preferred=(), *, costume=False, group=()):
    """Select only an unambiguous candidate; never pick the first alternative."""
    preferred=set(preferred);group=set(group)
    eligible=[c for c in choices if not c['review_required'] and not c['missing_models']
              and (costume or set(c['models']).issubset(group))]
    if not costume and preferred:
        eligible=[c for c in eligible if set(c['models'])==preferred]
    # Multiple graphs for identical models can still disagree on materials.
    # Do not select a source graph simply because the meshes coincide.
    return eligible[0] if len(eligible)==1 else None


def checked_for_choice(plan,choice):
    """Apply an explicit reviewed assembly, retaining ready non-model resources.

    Graph scope is deliberately limited to the selected source definitions.
    The caller may explicitly check other graph files afterward.
    """
    if choice['missing_models']:
        raise ValueError('Assembly incomplete; missing models: '+', '.join(choice['missing_models']))
    models=set(choice['models']);graphs=set(choice['graphs'])
    return [r['path'] for r in plan['rows'] if r['status']=='ready' and
            (r['path'] in models or r['path'] in graphs or
             PurePosixPath(r['path']).suffix.lower() not in ({'.mmb','.bvm'}|GRAPH_EXTS))]
