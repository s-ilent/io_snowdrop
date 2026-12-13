"""Execute real browser review/extract/import headlessly (not modal UI interaction)."""
import sys,json
from pathlib import Path
from types import SimpleNamespace as N
args=sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,args[0])
from io_snowdrop import blender_browser as br
from io_snowdrop.browser_session import BrowserSession
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
br.register()
ar=Path(args[1]);cache=args[2];model=args[3]
try:
 br._session=BrowserSession(ar/'sdf.sdftoc',ar)
 row=br._session.resource_row(model)
 br._plan=br._session.review(row,related=True)
 s=br.state(bpy.context);s.cache=cache
 defaults=set(br._plan['default_checked'])
 for r in br._plan['rows']:
  item=s.planned.add();item.path=r['path'];item.label=Path(r['path']).name
  item.available=r['status']=='ready';item.status=r['status'];item.checked=item.path in defaults
 print('BROWSER PLAN',len(defaults),len(br._plan['rows']),flush=True)
 assert model in defaults,br._plan['diagnostics']
 op=N(_session=br._session,_generation=br._generation,action='import',rig_mode='affine',
      textures='',native_graph='',pack_textures=False,reconstruct_topology=True,auto_materials=True,
      report=lambda kinds,msg:print('BROWSER REPORT',kinds,msg,flush=True))
 result=br.SNOWDROP_OT_browser_review.execute(op,bpy.context)
 assert result=={'FINISHED'},result
 col=next(c for c in bpy.data.collections if 'source_material_summary' in c)
 summary=json.loads(col['source_material_summary']);warnings=json.loads(col['source_material_warnings'])
 print('BROWSER SUMMARY',json.dumps(summary),flush=True)
 print('BROWSER WARNINGS',json.dumps(warnings),flush=True)
 assert len(summary)>0 and all(r['kind']=='native' and r['image_roles'] for r in summary),summary
 print('BROWSER IMPORT PASS',flush=True)
finally:br.unregister()
