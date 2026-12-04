"""Blender 4.5+: blender -b --python-exit-code 1 --python tests/blender_physics_source_gate.py -- sample.mphys"""
import sys
import base64
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender_mphys import import_physics_source

paths=[Path(p) for p in sys.argv[sys.argv.index('--')+1:]]
assert paths
bpy.ops.wm.read_factory_settings(use_empty=True)
names=[import_physics_source(p).name for p in paths]
assert not bpy.data.objects and not bpy.data.actions
with tempfile.TemporaryDirectory() as tmp:
    blend=str(Path(tmp)/'physics.blend')
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.wm.open_mainfile(filepath=blend)
    for p,name in zip(paths,names):
        raw=p.read_bytes();txt=bpy.data.texts[name];row=json.loads(txt.as_string())
        assert txt.use_fake_user and row['status']=='envelope_decoded'
        assert base64.b64decode(row['raw_base64'])==raw
        assert hashlib.sha256(raw).hexdigest()==row['sha256']
    assert not bpy.data.objects and not bpy.data.actions
print('PHYSICS SOURCE SAVE/REOPEN PASS')
