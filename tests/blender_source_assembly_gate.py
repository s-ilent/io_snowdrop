"""Original archive source-assembly acceptance in Blender 4.5+.

Usage: blender -b --python-exit-code 1 --python tests/blender_source_assembly_gate.py -- <archive-dir> <cache-dir>
Tests reviewed variant selection, graph-scoped dependencies, real extraction and native import.
Unavailable assets are explicitly reported, not counted as passes.
"""
import sys,json
from pathlib import Path,PurePosixPath
from types import SimpleNamespace as N
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop import blender_browser as br
from io_snowdrop.browser_session import BrowserSession
from io_snowdrop.character_assembly import checked_for_choice,material_graph_scope

args=sys.argv[sys.argv.index('--')+1:]
arc=Path(args[0]);cache=Path(args[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
br.register()
br._session=BrowserSession(arc/'sdf.sdftoc',arc)
cases=[
 ('rayman 01','chr_rayman_01_visuals',250,2),
 ('rayman 01','skn_rayman_01_costumeshop',239,2),
 ('skeleton 01','chr_skeleton_01_visuals',94,3),
 ('seabreather 01','chr_seabreather_body_01_visuals',27,1),
 ('seabreather 01','chr_seabreather_head_01_visuals',44,1),
 ('seabreather 01','chr_seabreather_tail_01_visuals',7,1),
]
passed=0;skipped=0
try:
 for query,label,expected,model_count in cases:
    rows,_=br._session.browse('characters',query)
    assert rows,query
    plan=br._session.review(rows[0])
    choice=next((c for c in plan['assembly_candidates'] if c['label']==label),None)
    assert choice is not None,(query,label,[c['label'] for c in plan['assembly_candidates']])
    if choice['missing_models']:
        print('MISSING CORE',label,choice['missing_models'],flush=True);skipped+=1;continue
    assert len(choice['core_models'])==model_count,(label,choice['core_models'])
    br.invalidate_plan();br._plan=plan
    s=br.state(bpy.context);s.cache=str(cache);s.planned.clear();s.assemblies.clear()
    defaults=set(plan['default_checked'])
    for row in plan['rows']:
        item=s.planned.add();item.path=row['path'];item.label=PurePosixPath(row['path']).name
        item.available=row['status']=='ready';item.status=row['status'];item.checked=row['path'] in defaults
    s.assembly_index=choice['id'];s.applied_assembly=plan['default_assembly']
    result=bpy.ops.snowdrop.apply_assembly(generation=br._generation)
    assert result=={'FINISHED'},(label,result)
    chosen=[r.path for r in s.planned if r.checked]
    assert set(chosen)==set(checked_for_choice(plan,choice))
    assert material_graph_scope(plan,chosen,s.applied_assembly)==choice['graphs']
    before=set(bpy.data.collections)
    op=N(_session=br._session,_generation=br._generation,action='import',rig_mode='affine',
          textures='',native_graph='',pack_textures=False,reconstruct_topology=True,
          auto_materials=True,eye_parallax_scale=0.,morphs=False,raw_correctives=False,
          hierarchy_animation='',report=lambda kinds,msg:print('BROWSER REPORT',kinds,msg,flush=True))
    result=br.SNOWDROP_OT_browser_review.execute(op,bpy.context)
    assert result=={'FINISHED'},(label,result)
    col=next(c for c in bpy.data.collections if c not in before and 'snowdrop_assembly_review' in c)
    info=json.loads(col['snowdrop_assembly_review'])
    rigs=[o for o in col.objects if o.type=='ARMATURE']
    assert len(rigs)==1 and rigs[0]['source_control_count']==expected,(label,[(r.name,r.get('source_control_count')) for r in rigs])
    assert set(info['models'])==set(choice['core_models']) and info['material_graphs']==choice['graphs']
    evidence_summary=json.loads(col['snowdrop_section_evidence_summary'])
    assert evidence_summary['graphs']==choice['graphs']
    meshes=[o for o in col.objects if o.type=='MESH']
    records=[json.loads(o['snowdrop_section_evidence']) for o in meshes]
    assert evidence_summary['sections']==len(meshes)
    assert any(r['targets'] for r in records),(label,evidence_summary)
    for o,r in zip(meshes,records):
        assert r['mesh']==o['source_mesh']
        assert set(r['sources'])==set(json.loads(o['source_paths']))
        assert r['runtime_visibility']=='not evaluated'
        assert all(t['source_graph'] in choice['graphs'] for t in r['targets'])
        assert all(t['mesh']==r['mesh'] for t in r['targets'])
    print('SECTION EVIDENCE',label,evidence_summary,flush=True)
    summary=json.loads(col['source_material_summary'])
    warnings=json.loads(col['source_material_warnings'])
    print('ASSEMBLY PASS',json.dumps({'label':label,'controls':expected,'models':model_count,
         'sections':len(summary),'native':sum(r['kind']=='native' for r in summary),
         'textured':sum(bool(r['image_roles']) for r in summary),'checked':len(chosen),
         'warnings':warnings,'provenance':info}),flush=True)
    passed+=1
    # Release imported data; preserve the open archive and browser registration.
    for o in list(col.objects):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.collections.remove(col)
 print('NATIVE ASSEMBLY COMPLETE',passed,'passed',skipped,'unavailable',flush=True)
finally:
 br.unregister()
