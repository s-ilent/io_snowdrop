"""Blender 4.5+: blender -b --python-exit-code 1 --python tests/blender_animation_source_gate.py -- clip.anim"""
import sys
import base64
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender_animation_source import import_animation_source

path = Path(sys.argv[sys.argv.index('--')+1])
raw = path.read_bytes()
bpy.ops.wm.read_factory_settings(use_empty=True)
txt = import_animation_source(path)
name = txt.name
assert len(bpy.data.objects) == 0 and len(bpy.data.actions) == 0
with tempfile.TemporaryDirectory() as temp:
    blend = str(Path(temp)/'source.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.wm.open_mainfile(filepath=blend)
    txt = bpy.data.texts[name]
    row = json.loads(txt.as_string())
    assert txt.use_fake_user
    assert base64.b64decode(row['raw_base64']) == raw
    assert row['sha256'] == hashlib.sha256(raw).hexdigest()
    assert len(bpy.data.objects) == 0 and len(bpy.data.actions) == 0
print('ANIMATION SOURCE SAVE/REOPEN PASS')
