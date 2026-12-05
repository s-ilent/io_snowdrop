"""Opt-in, dependency-graph evaluated shape-key drivers; no Python callbacks."""
import json
from .facial_drivers import plan, validate_control
from .native_bindings import FacialInput
from .mmb24 import require
from .coordinates import rig_uses_legacy_axes


def install_facial(rig, objects):
    require('source_control_count' in rig,'facial drivers require source-pose rig')
    raw_axes=bool(rig['source_raw_axes'])
    legacy_axes=rig_uses_legacy_axes(rig)
    controls={b['source_name']:b for b in rig.data.bones if b.get('source_control',False)}
    require(len(controls)==rig['source_control_count'],'ambiguous facial control names')
    pending=[]
    for obj in objects:
        if 'snowdrop_source_facial_bindings' not in obj:continue
        keys=obj.data.shape_keys;require(keys is not None,'facial target has no shape keys')
        require(not keys.animation_data or not keys.animation_data.drivers,'facial target already has drivers')
        seen=set()
        for row in json.loads(obj['snowdrop_source_facial_bindings']):
            name=row['shape'];require(name not in seen and name in keys.key_blocks,'missing or duplicate facial shape '+name);seen.add(name)
            require('unresolved' not in row and 'source' in row,'unresolved facial source '+name)
            src=row['source'];pb=None
            if isinstance(src,dict):
                require(set(src)=={'bone','root','component','translate','scale','mirror'},'unsupported facial source record')
                src=FacialInput(**src);require(src.bone in controls and src.root in controls,'missing facial control')
                bone=controls[src.bone];root=controls[src.root];pb=rig.pose.bones[bone.name]
                validate_control(bone.parent.get('source_name') if bone.parent else None,src,
                                 tuple(v for r in bone.matrix_local for v in r),tuple(v for r in root.matrix_local for v in r),
                                 quaternion=pb.rotation_mode=='QUATERNION',constrained=bool(pb.constraints))
                require(bone.inherit_scale=='FULL' and bone.use_inherit_rotation and bone.use_local_location,'unsupported facial inheritance')
            pending.append((obj,keys.key_blocks[name],pb,plan(src,raw_axes,legacy_axes=legacy_axes)))
    require(bool(pending),'no graph facial targets matched')
    installed=[]
    try:
        for obj,key,pb,spec in pending:
            old=(key.slider_min,key.slider_max,key.value)
            fc=key.driver_add('value');installed.append((key,old));driver=fc.driver;driver.type='SCRIPTED'
            key.slider_min=-1.;key.slider_max=1.
            for name,prop,index in spec.channels:
                var=driver.variables.new();var.name=name;var.type='SINGLE_PROP';target=var.targets[0];target.id=rig
                target.data_path=pb.path_from_id(prop)+f'[{index}]'
            driver.expression=spec.expression
            require(driver.is_simple_expression,'facial driver expression requires unsafe evaluation')
    except Exception:
        for key,(lo,hi,val) in reversed(installed):
            key.driver_remove('value');key.slider_min=lo;key.slider_max=hi;key.value=val
        raise
    for obj,_,_,_ in pending:obj['snowdrop_morph_mode']='Experimental native facial drivers: candidate XYZ radians; signed weights'
    return len(pending)
