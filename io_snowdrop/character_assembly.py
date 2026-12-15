"""Source-backed model assembly candidates, not a graph runtime.

A MeshSkinned target proves a model reference, not simultaneous visibility.
Never union independent visuals or infer a relationship from dictionary strings.
"""
from pathlib import PurePosixPath
import re
from .bv2 import Table
from .dependencies import resource_path
from .graph_bindings import graph_nodes, connections
from .mmb24 import require

GRAPH_EXTS={'.mcompoundnode','.mgraphobject'}
MAX_TARGETS=8192
MAX_CHOICES=256


def model_identities(paths):
    """Search tokens only: native model names may differ from their folder."""
    result=set()
    for path in paths:
        stem=PurePosixPath(path).stem.casefold()
        base=re.split(r'_rig(?:_|$)',stem,maxsplit=1)[0]
        if not base.startswith('chr_'):continue
        base=base.removeprefix('chr_').removeprefix('her_')
        base=base.removesuffix('_costumeshop')
        if len(base)>=5:result.add(base)
    return sorted(result)


def graph_role(path,group,root):
    """Context hint only; mesh membership always comes from the graph."""
    stem=PurePosixPath(path).stem.casefold()
    folder=PurePosixPath(root).name.casefold().removeprefix('chr_').removeprefix('her_')
    identities=set(model_identities(group))|{folder}
    if stem.startswith('chr_') and stem.endswith('_visuals') and stem[4:-8]==folder:
        return 'main_visuals'
    if stem.startswith('skn_') and stem[4:] in identities:return 'main_gear'
    if 'costumeshop' in stem:return 'shop'
    return 'other'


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
                                             if isinstance(k,str) and ('visib' in k.casefold() or 'enable' in k.casefold())],
                        # Observed in the original Teensie visuals/variant
                        # graphs. Do not evaluate the runtime skeleton signal.
                        'conditional_prop':any(q==0 and a in nodes and
                            nodes[a].get('type')=='internal:Compound' and
                            nodes[a].get('name')=='character_prop_visibility_by_skeleton'
                            for a,p,q in incoming.get(key,()))})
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


def candidates_for(plan, *, group=(), gears=(), root=''):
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
        optional=[p for p in models if all(t.get('conditional_prop',False)
                  for t in records if canonical.get(t['model'],t['model'])==p)]
        core=[p for p in models if p not in optional]
        missing=[p for p in core if rows.get(p,{}).get('status')!='ready']
        # A named runtime prop-visibility operator establishes a conditional
        # accessory, not a default boolean. Leave it unchecked initially.
        conditional=not conventional_family(core) or any(t['visibility_fields'] for t in records)
        dependencies=dependency_paths(plan,graphs,core)
        missing_dependencies=[p for p in dependencies if p not in models and rows.get(p,{}).get('status')!='ready']
        choices.append({'id':len(choices),'label':label,'kind':kind,
                        'dependencies':dependencies,'missing_dependencies':missing_dependencies,
                        'graphs':graphs,'models':models,'core_models':core,
                        'optional_models':optional,'targets':records,
                        'role':graph_role(graphs[0],group,root) if kind=='graph' and root else kind,
                        'missing_models':missing,'review_required':conditional,
                        'visibility':'not evaluated'})
    if gear_paths:
        # The costume file, not graph filename similarity, establishes which
        # gear graphs belong to this outfit. No arbitrary dependency graph.
        if all(evidence.get(p) for p in gear_paths):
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
    order={'main_visuals':0,'main_gear':1,'shop':2}
    choices.sort(key=lambda c:(order.get(c['role'],3),c['label'].casefold(),c['graphs']))
    for i,choice in enumerate(choices):choice['id']=i
    return choices


def default_choice(choices, preferred=(), *, costume=False, group=()):
    """Resolve identity ambiguity before checking archive availability."""
    preferred=list(preferred);group=set(group)
    eligible=[c for c in choices if costume or set(c['core_models']).issubset(group)]
    if not costume:
        # For a conventional playable body, the exact main visuals resource
        # is a context hint. It may omit pieces used only by world-map outfits.
        # Never select high-poly or another independent context just because
        # its resources happen to be available.
        if preferred:
            main=[c for c in eligible if c['role']=='main_visuals' and preferred[0] in c['core_models']]
            if not main:main=[c for c in eligible if c['role']=='main_gear' and preferred[0] in c['core_models']]
            eligible=main or [c for c in eligible if set(c['core_models'])==set(preferred)]
        else:
            main=[c for c in eligible if c['role']=='main_gear']
            if main and not any(c['role']=='main_visuals' for c in eligible):eligible=main
    # A missing or conditional alternative cannot make another graph unique.
    if len(eligible)!=1:return None
    choice=eligible[0]
    return choice if choice['core_models'] and not choice['review_required'] and not choice['missing_models'] else None


def dependency_paths(plan,graphs,models):
    """Bounded closure of graph reference candidates, not a runtime evaluation.

    Keep exact selected models and their selected source graphs. Other model
    references must never pull in alternate rigs. Include the explicitly
    selected non-graph metadata (e.g. the costume definition).
    """
    canonical=canonical_paths(plan)
    models=set(models)
    rows={r['path'] for r in plan['rows']}
    roots=set(graphs)|models
    for key in plan.get('selected',()):
        p=canonical.get(key,key)
        if PurePosixPath(p).suffix.lower() not in ({'.mmb','.bvm'}|GRAPH_EXTS):
            roots.add(p)
    seen=set();pending=list(roots)
    edges=plan.get('reference_edges',{})
    while pending:
        p=pending.pop()
        if p in seen:continue
        seen.add(p)
        for key in edges.get(p,()):
            q=canonical.get(key,key)
            if PurePosixPath(q).suffix.lower() in ('.mmb','.bvm') and q not in models:
                continue
            # The original traversal already bounded the plan. Report
            # unresolved references without walking resources outside it.
            if q not in seen:
                if q in rows:pending.append(q)
                else:seen.add(q)
    return sorted(seen)


def checked_for_choice(plan,choice):
    """Apply the selected assembly and only its available dependency closure."""
    if choice['missing_models']:
        raise ValueError('Assembly incomplete; missing models: '+', '.join(choice['missing_models']))
    if not choice['core_models']:
        raise ValueError('All referenced models are conditional; choose models manually')
    selected=set(choice['dependencies'])
    return [r['path'] for r in plan['rows'] if r['status']=='ready' and r['path'] in selected]


def material_graph_scope(plan,chosen,applied=-1):
    """Keep source definitions separate from their dependency graph files.

    Explicit extra graph selections outside the chosen closure remain
    respected. An unchecked source graph is never used.
    """
    chosen=set(chosen)
    graphs={p for p in chosen if PurePosixPath(p).suffix.lower() in GRAPH_EXTS}
    choices=plan.get('assembly_candidates',[])
    if 0<=applied<len(choices):
        choice=choices[applied]
        graphs=(graphs&set(choice['graphs']))|(graphs-set(choice['dependencies']))
    return sorted(graphs)
