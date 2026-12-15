"""Original archive browser compatibility scan and optional Action range gate."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop import blender_browser as br
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action
from io_snowdrop.browser_session import BrowserSession
from io_snowdrop.anim_container import parse
args=sys.argv[sys.argv.index('--')+1:]
ar,root=map(Path,args[:2])
folder=root/'steambot/baked/art/characters/chr_rayman_01/rig'
paths=[folder/'chr_rayman_01_rig_realtime.mmb',folder/'chr_rayman_01_rig_realtime_hair.mmb']
bpy.ops.wm.read_factory_settings(use_empty=True)
br.register()
try:
    col,rig,w=import_models(bpy.context,paths,morphs=False,rig_mode='affine',
        compatible_skeletons=True,auto_materials=False)
    rig.select_set(True);bpy.context.view_layer.objects.active=rig
    br._session=BrowserSession(ar/'sdf.sdftoc',ar)
    state=br.state(bpy.context);state.view='animations';state.query='rayman hub'
    state.animation_format='.anim'
    assert bpy.ops.snowdrop.scan_animations()=={'FINISHED'}
    print('BROWSER SCAN',state.scan_status,flush=True)
    assert state.scan_status.startswith('13/20'),state.scan_status
    state.compatibility='ready'
    assert len(br._rows)==13 and all(r['status']=='direct' for r in br._rows)
    portal=next(r for r in br._rows if 'portal_enter' in r['name'])
    state.compatibility='issues'
    assert len(br._rows)==7 and sum(r['status']=='alternate' for r in br._rows)==6
    entry,_=br._session.catalog.resolve(portal['path'])
    raw=br._session.catalog.read(entry)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/portal['name'];path.write_bytes(raw)
        clip=parse(raw);scene=bpy.context.scene
        scene.use_preview_range=True;scene.frame_preview_start=20;scene.frame_preview_end=50
        scene.frame_start=10;scene.frame_end=60;scene.frame_set(20)
        action=import_action(bpy.context,rig,path,start=2.25,fit_range=True)
        end=math.ceil(2.25+(clip.frames-1)*scene.render.fps/scene.render.fps_base/clip.rate)
        assert (scene.frame_start,scene.frame_end)==(2,end)
        assert (scene.frame_preview_start,scene.frame_preview_end)==(2,end)
        assert abs(scene.frame_current+scene.frame_subframe-2.25)<1e-6
        assert rig.animation_data.action==action
        state0=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
        inactive=import_action(bpy.context,rig,path,start=100.,activate=False,fit_range=True)
        assert rig.animation_data.action==action
        assert (scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)==state0
        print('ACTION RANGE PASS',clip.frames,2,end,scene.frame_current,scene.frame_subframe,flush=True)
finally:br.unregister()
