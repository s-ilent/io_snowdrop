"""Blender 4.5+: blender -b --python-exit-code 1 --python tests/blender_animation_system_gate.py -- sample.manimsys sample.serveranim"""
import sys
import base64
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender_animation_system import import_animation_system_source

paths=[Path(p) for p in sys.argv[sys.argv.index('--')+1:]]
assert paths
bpy.ops.wm.read_factory_settings(use_empty=True)
names=[import_animation_system_source(p).name for p in paths]
assert not bpy.data.objects and not bpy.data.actions
with tempfile.TemporaryDirectory() as temp:
    blend=str(Path(temp)/'animation_system.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.wm.open_mainfile(filepath=blend)
    for path,name in zip(paths,names):
        raw=path.read_bytes();txt=bpy.data.texts[name];row=json.loads(txt.as_string())
        assert txt.use_fake_user
        assert base64.b64decode(row['raw_base64'])==raw
        assert hashlib.sha256(raw).hexdigest()==row['sha256']
        assert row['status'] in ('decoded','graph_indexed')
    assert not bpy.data.objects and not bpy.data.actions
print('ANIMATION SYSTEM SOURCE SAVE/REOPEN PASS')
