"""Blender 4.5+: blender -b --python-exit-code 1 --python tests/blender_dependency_gate.py -- graph.mcompoundnode extracted_root"""
import sys
import base64
import hashlib
import json
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop.blender_dependencies import capture_local,persist

path,root=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
snap=capture_local(path,root)
txt=persist(snap,path.name); name=txt.name
assert not bpy.data.objects and not bpy.data.actions
with tempfile.TemporaryDirectory() as tmp:
    f=str(Path(tmp)/'graph.blend')
    bpy.ops.wm.save_as_mainfile(filepath=f)
    bpy.ops.wm.open_mainfile(filepath=f)
    txt=bpy.data.texts[name]
    assert txt.use_fake_user
    row=json.loads(txt.as_string())
    assert row==snap
    for item in row['resources'].values():
        if 'raw_base64' in item:
            assert hashlib.sha256(base64.b64decode(item['raw_base64'])).hexdigest()==item['sha256']
    assert not bpy.data.objects and not bpy.data.actions
print('DEPENDENCY SOURCE SAVE/REOPEN PASS')
