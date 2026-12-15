"""Exact section-level graph provenance, not a runtime visibility evaluator."""
from pathlib import Path
import math
from .bv2 import Table, Record, Special, TaggedInt, TaggedFloat


def source_atom(value):
    """Bounded snapshot; the original graph remains authoritative."""
    if isinstance(value,TaggedInt):
        return {'kind':'tagged_int','word':value.word,'mode':value.mode}
    if isinstance(value,TaggedFloat):
        return {'kind':'tagged_float','word':value.word}
    if isinstance(value,Record):
        return {'kind':'record','tag':value.tag,'words':list(value.words)}
    if isinstance(value,Special):
        return {'kind':'special','index':value.index}
    if isinstance(value,Table):
        # Do not expand arbitrary shared DAGs.
        return {'kind':'table','array_count':len(value.array),
                'pair_count':len(value.pairs),'detail':'refer to original graph'}
    if isinstance(value,float) and not math.isfinite(value):
        return {'kind':'nonfinite','detail':str(value)}
    if isinstance(value,(str,int,float,bool)) or value is None:return value
    return {'kind':'unsupported','type':type(value).__name__}


def visibility_fields(node):
    return [{'field':k,'value':source_atom(v)} for k,v in node.pairs
            if isinstance(k,str) and ('visib' in k.casefold() or 'enable' in k.casefold())]


def incoming_evidence(node,node_id,source_pin,target_pin):
    row={'node':node_id,'pin':source_pin,'target_pin':target_pin,
         'type':None,'name':None,'label':None}
    if node is None:return row
    for key in ('type','name','label'):
        value=node.get(key)
        if isinstance(value,str):row[key]=value
    if target_pin==0 and row['type']=='native:Constant':
        row['constant']={'value_type':source_atom(node.get('valueType')),
                         'value':source_atom(node.get('value'))}
    return row


def visibility_candidate(target):
    if target.get('visibility_fields') or target.get('conditional_prop'):return True
    trace=target.get('visibility_trace')
    if trace is not None:
        return trace['kind'] not in ('literal_bool','unconnected')
    return any(e['target_pin']==0 for e in target.get('incoming',()))


def build_section_index(plan, graph_paths, model_paths):
    """Map selected source graph targets to exact extracted paths.

    Resolve only aliases established by the archive plan; no basename
    matching, and no inference that empty MeshName means all sections.
    """
    canonical={}
    for row in plan['rows']:
        canonical[row['path']]=row['path']
        for alias in row.get('requested',()):canonical[alias]=row['path']
    by_section={};unmapped=[];missing=[]
    evidence=plan.get('assembly_graphs',{})
    graphs=list(dict.fromkeys(graph_paths))
    for graph in graphs:
        if graph not in evidence:
            missing.append(graph);continue
        for target in evidence[graph]:
            model=canonical.get(target['model'],target['model'])
            if model not in model_paths:continue
            row=dict(target,source_graph=graph,model_resource=model)
            if not target['mesh']:
                unmapped.append(row);continue
            key=(str(Path(model_paths[model])),target['mesh'])
            by_section.setdefault(key,[]).append(row)
    return {'by_section':by_section,'unmapped':unmapped,
            'graphs':graphs,'missing_graphs':missing}


def section_record(index, sources, mesh):
    """Preserve each deduplicated source alias and every matching node."""
    paths=list(dict.fromkeys(str(Path(p)) for p in sources))
    targets=[t for p in paths for t in index['by_section'].get((p,mesh),())]
    tokens={t['visibility_trace']['token'] for t in targets
            if t.get('visibility_trace',{}).get('kind')=='literal_bool'}
    if not targets:
        status=('unknown_graph_evidence' if not index['graphs'] or index['missing_graphs']
                else 'unreferenced_in_selected_graphs')
    elif any(visibility_candidate(t) for t in targets) or len(tokens)>1:
        status='candidate_visibility'
    elif len(tokens)==1 and all(t.get('visibility_trace',{}).get('kind')=='literal_bool' for t in targets):
        status='literal_visibility'
    else:status='referenced_no_recognized_visibility'
    return {'schema':'snowdrop.section-evidence/1','mesh':mesh,'sources':paths,
            'status':status,'targets':targets,'runtime_visibility':'not evaluated'}


def summarize_sections(index, sections):
    keys={(p,r['mesh']) for r in sections for p in r['sources']}
    unmatched=[t for k,rows in index['by_section'].items() if k not in keys for t in rows]
    unmatched.extend(index['unmapped'])
    counts={}
    for row in sections:
        status=row['status'];counts[status]=counts.get(status,0)+1
    return {'schema':'snowdrop.section-evidence-summary/1',
            'graphs':index['graphs'],'missing_graph_evidence':index['missing_graphs'],
            'sections':len(sections),'counts':counts,'unmatched_target_count':len(unmatched),
            'unmatched_target_examples':[
                {k:t[k] for k in ('source_graph','model_resource','mesh','graph','node')}
                for t in unmatched[:64]],
            'runtime_visibility':'not evaluated'}
