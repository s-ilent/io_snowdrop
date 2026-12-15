"""Native original-model Action reuse acceptance.
blender -b -t 2 --python-exit-code 1 --python tests/blender_action_library_gate.py -- portal_enter.anim portal_exit.anim alternate.anim body.mmb hair.mmb
"""
import sys, tempfile, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
import numpy as np
import io_snowdrop
from io_snowdrop.blender import import_models
from io_snowdrop.blender_action import import_action, rig_bake_identity, rig_controls
from io_snowdrop.blender_action_library import matching_actions, activate_baked_action
from io_snowdrop.mmb24 import FormatError

args=sys.argv[sys.argv.index('--')+1:]
clip,second,alternate=map(Path,args[:3]);paths=[Path(p) for p in args[3:]]
bpy.ops.wm.read_factory_settings(use_empty=True)
io_snowdrop.register()
scene=bpy.context.scene
scene.render.fps=24;scene.render.fps_base=1

def import_rig(**kwargs):
    return import_models(bpy.context,paths,rig_mode='affine',morphs=False,
                         compatible_skeletons=True,auto_materials=False,
                         use_legacy_preview=False,**kwargs)[1]

def poses(rig):
    bpy.context.view_layer.update()
    return np.array([np.array(rig.pose.bones[b.name].matrix) for b in rig_controls(rig)[0]])

def reject(rig,action,reason):
    ad=rig.animation_data;old=ad.action if ad else None
    before=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)
    try:activate_baked_action(bpy.context,rig,action,fit_range=True)
    except FormatError as exc:assert reason in str(exc),(reason,str(exc))
    else:raise AssertionError('Accepted incompatible action: '+reason)
    assert (rig.animation_data.action if rig.animation_data else None)==old
    assert before==(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe)

rig=import_rig()
a=import_action(bpy.context,rig,clip,start=2.25)
b=import_action(bpy.context,rig,second,start=1000.,activate=False)
old=bpy.data.actions.new('unverified old Action')
assert set(matching_actions(rig))=={a,b}
reject(rig,old,'unverified bake identity')
assert rig.animation_data.action==a
activate_baked_action(bpy.context,rig,b,fit_range=True)
assert rig.animation_data.action==b and rig.animation_data.action_slot==b.slots[0]
assert scene.frame_start==1000 and scene.frame_current==1000
activate_baked_action(bpy.context,rig,a,fit_range=True)
assert scene.frame_start==2 and abs(scene.frame_current+scene.frame_subframe-2.25)<1e-6
assert scene.frame_end==math.ceil(a.frame_range[1])
rig2=import_rig()
assert rig_bake_identity(rig)==rig_bake_identity(rig2)
assert set(matching_actions(rig2))=={a,b}
activate_baked_action(bpy.context,rig2,a)
for frame in (2.25,12.25,25.05):
    scene.frame_set(math.floor(frame),subframe=frame%1)
    assert np.max(np.abs(poses(rig)-poses(rig2)))<1e-5
other=import_rig(raw_axes=True)
assert not matching_actions(other)
reject(other,a,'different or unverified')
alt_rig=import_rig(hierarchy_animation=str(alternate))
assert not matching_actions(alt_rig)
reject(alt_rig,a,'different or unverified')
alt_action=import_action(bpy.context,alt_rig,alternate)
assert matching_actions(alt_rig)==[alt_action]
assert set(matching_actions(rig))=={a,b}
reject(rig,alt_action,'different or unverified')
scene.render.fps=30
reject(rig,a,'Scene FPS differs')
scene.render.fps=24
track=rig.animation_data.nla_tracks.new()
reject(rig,a,'Deactivate NLA')
rig.animation_data.nla_tracks.remove(track)
# Register/unregister gate and persistence across a real .blend roundtrip.
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
assert bpy.ops.snowdrop.action_library.poll()
with tempfile.TemporaryDirectory() as td:
    out=str(Path(td)/'reuse.blend')
    names=rig.name,rig2.name,a.name
    bpy.ops.wm.save_as_mainfile(filepath=out)
    bpy.ops.wm.open_mainfile(filepath=out)
    scene=bpy.context.scene
    rig,rig2=(bpy.data.objects[n] for n in names[:2])
    a=bpy.data.actions[names[2]]
    assert rig_bake_identity(rig)==rig_bake_identity(rig2)
    assert a in matching_actions(rig2)
    activate_baked_action(bpy.context,rig2,a,fit_range=True)
    assert rig2.animation_data.action==a
    assert abs(scene.frame_current+scene.frame_subframe-2.25)<1e-6
io_snowdrop.unregister()
print('ACTION LIBRARY NATIVE PASS',flush=True)
