"""Verify material presentation changes without altering shader computation."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from io_snowdrop import blender_material_layout as layout
from io_snowdrop.blender import import_models
from unittest.mock import patch

def value(s):
    if not hasattr(s,'default_value'):return None
    v=s.default_value
    try:return tuple(v)
    except TypeError:return v if isinstance(v,(int,float,str,bool)) else str(v)

def signature(tree):
    return (sorted((n.name,n.bl_idname,getattr(n,'operation',None),
                    getattr(n,'blend_type',None),
                    getattr(getattr(n,'image',None),'name',None),
                    [(s.identifier,value(s)) for s in n.inputs],
                    [(s.identifier,value(s)) for s in n.outputs])
                   for n in tree.nodes if n.type!='FRAME'),
            sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in tree.links))

original=layout.layout_material
results=[]
def checked(tree):
    before=signature(tree)
    original(tree)
    assert signature(tree)==before
    frames=[n for n in tree.nodes if n.type=='FRAME']
    assert frames and len({f['snowdrop_layout_stage'] for f in frames})==len(frames)
    assert all(n.parent is not None for n in tree.nodes if n.type not in ('FRAME','BSDF_PRINCIPLED','OUTPUT_MATERIAL'))
    assert all(n.parent is None for n in tree.nodes if n.type in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'))
    # Every child has a distinct location inside its semantic frame.
    for frame in frames:
        children=[n for n in tree.nodes if n.parent==frame]
        assert len({tuple(n.location) for n in children})==len(children)
    # Repeat layout: no frames duplicated, no socket or link changes.
    original(tree)
    assert signature(tree)==before
    assert len([n for n in tree.nodes if n.type=='FRAME'])==len(frames)
    results.append(dict(nodes=len(before[0]),links=len(before[1]),frames=[f.label for f in frames]))
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
folder=root/'steambot/baked/art/characters/chr_rayman_01/rig'
paths=[folder/'chr_rayman_01_rig_realtime.mmb',folder/'chr_rayman_01_rig_realtime_hair.mmb']
graph=next(root.rglob('chr_rayman_01_visuals.mcompoundnode'))
bpy.ops.wm.read_factory_settings(use_empty=True)
with patch.object(layout,'layout_material',side_effect=checked):
    col,rig,w=import_models(bpy.context,paths,morphs=False,rig_mode='affine',compatible_skeletons=True,
                            resource_root=str(root),material_graphs=[graph],eye_parallax_scale=.00333)
assert len(results)==10,results
assert any(any('parallax' in f.lower() for f in r['frames']) for r in results),results
assert any(any('histogram' in f.lower() for f in r['frames']) for r in results),results
print('LAYOUT PASS',json.dumps(results),flush=True)
