"""Blender 4.5+: blender -b --python-exit-code 1 --python tests/blender_juice_gate.py -- sample.juice"""
import sys
import base64
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender_juice import import_juice_source

path=Path(sys.argv[sys.argv.index('--')+1])
raw=path.read_bytes()
bpy.ops.wm.read_factory_settings(use_empty=True)
txt=import_juice_source(path);name=txt.name
assert not bpy.data.objects and not bpy.data.actions
with tempfile.TemporaryDirectory() as tmp:
    blend=str(Path(tmp)/'juice.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.wm.open_mainfile(filepath=blend)
    txt=bpy.data.texts[name];row=json.loads(txt.as_string())
    assert txt.use_fake_user
    assert row['sha256']==hashlib.sha256(raw).hexdigest()
    assert base64.b64decode(row['raw_base64'])==raw
    assert not bpy.data.objects and not bpy.data.actions
print('JUICE SOURCE SAVE/REOPEN PASS')
