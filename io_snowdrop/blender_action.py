"""Native Blender 4.5 layered Actions for source-pose rigs."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import math
import numpy as np
import bpy
from bpy.props import BoolProperty, FloatProperty, StringProperty
from bpy_extras.io_utils import ImportHelper
from .mmb24 import require
from .animation_reference import choose_reference, local_reference
from .anim_container import parse
from .action_plan import ActionPlan
from .coordinates import axis_matrix, axis_convention, rig_uses_legacy_axes
from .action_identity import bake_identity


def active_rig(context):
    obj=context.active_object
    if obj is not None and obj.type=='ARMATURE':
        return obj
    if obj is not None and obj.parent is not None and obj.parent.type=='ARMATURE':
        return obj.parent
    return None


def animation_target_error(rig):
    if rig is None or rig.type!='ARMATURE':
        return 'Select the imported character armature or one of its meshes.'
    if 'source_control_count' not in rig:
        if str(rig.get('snowdrop_rig_mode','')).startswith('Neutral bind'):
            return 'This character uses a Neutral bind rig. Reimport the model with Rig mode: Source pose (animation-ready).'
        return 'This armature has no Snowdrop source controls. Select a Source pose rig or reimport the model.'
    return ''


def rig_controls(rig):
    error=animation_target_error(rig)
    require(not error,error)
    controls=sorted((b for b in rig.data.bones if b.get('source_control',False)),key=lambda b:b['source_index'])
    require([b['source_index'] for b in controls]==list(range(rig['source_control_count'])),'invalid source control indices')
    names={b.name:i for i,b in enumerate(controls)}
    raw_axes=bool(rig['source_raw_axes'])
    axis=np.eye(4);axis[:3,:3]=axis_matrix(raw_axes,rig_uses_legacy_axes(rig))
    bones=[];rests=[]
    inheritance=rig.get('source_scale_inheritance','FULL')
    require(inheritance in ('FULL','NONE'),'unknown source scale inheritance')
    for b in controls:
        require(b.parent is None or b.parent.name in names,'source control parent is a helper')
        require(not b.use_deform and b.inherit_scale==inheritance and b.use_inherit_rotation and b.use_local_location,
                'source control inheritance was modified: '+b.name)
        require(rig.pose.bones[b.name].rotation_mode=='QUATERNION','source control rotation mode was modified: '+b.name)
        rest=np.array(b['source_rest_global']).reshape(4,4)
        require(np.max(np.abs(np.array(b.matrix_local)-axis@rest@axis.T))<1e-4,'source control rest was modified: '+b.name)
        bones.append(SimpleNamespace(name=b['source_name'],parent=-1 if b.parent is None else names[b.parent.name],matrix=tuple(b['source_local_matrix'])))
        rests.append(rest)
    return controls,bones,rests,raw_axes


def rig_bake_identity(rig, control_data=None):
    """Identity of baked channels, not merely source clip compatibility."""
    controls,bones,rests,raw_axes=control_data if control_data is not None else rig_controls(rig)
    return bake_identity(
        [(b.name,source.name,source.parent,source.matrix,rest.ravel().tolist())
         for b,source,rest in zip(controls,bones,rests)],
        axis_convention(raw_axes,rig_uses_legacy_axes(rig)),
        rig.get('source_scale_inheritance','FULL'))


def rig_source_paths(rig):
    return [bpy.path.abspath(str(child['source_path'])) for child in rig.children
            if child.get('source_path')]


def automatic_reference(rig,path):
    reference=local_reference(rig_source_paths(rig),path)
    if reference is not None:return reference
    # Reuse an already-open archive session, if present. Never open a new archive
    # or search arbitrary directories as a side effect of importing a clip.
    from .blender_browser import automatic_animation_reference
    return automatic_animation_reference(rig)


def import_action(context,rig,path, *, start=1.,activate=True,reference_model=None,reference_resolver=None,fit_range=False):
    path=Path(path);raw=path.read_bytes();clip=parse(raw)
    controls,bones,rests,raw_axes=rig_controls(rig)
    legacy_axes=rig_uses_legacy_axes(rig)
    identity=rig_bake_identity(rig, (controls,bones,rests,raw_axes))
    def resolve():
        if reference_model is not None:return reference_model
        if reference_resolver is not None:return reference_resolver()
        return automatic_reference(rig,path)
    reference_model,reference_bones=choose_reference(clip,bones,resolve)
    if reference_model is not None:
        reference_path,reference_raw=reference_model
    plan=ActionPlan(clip,bones,rests,raw_axes,legacy_axes=legacy_axes,reference_bones=reference_bones)
    fps=context.scene.render.fps/context.scene.render.fps_base
    times,data=plan.bake(fps,start)
    if fit_range and activate:
        require(0<=math.floor(times[0])<=math.ceil(times[-1])<=1048574,'Action range outside supported scene frame limits')
    ad=rig.animation_data
    if activate and ad is not None:
        require(not ad.use_tweak_mode and not any(not track.mute for track in ad.nla_tracks),
                'Deactivate NLA/tweak mode before activating a Snowdrop Action')
        require(ad.action_blend_type=='REPLACE' and abs(ad.action_influence-1)<1e-6,
                'Use full Replace action influence before activating a Snowdrop Action')
    # Complete all decoding and binding before creating anything in the scene.
    action=bpy.data.actions.new(path.stem)
    old_action=ad.action if ad else None;old_slot=ad.action_slot if ad else None
    source_text=None
    scene=context.scene;old_range=(scene.frame_start,scene.frame_end,scene.frame_current,scene.frame_subframe,scene.frame_preview_start,scene.frame_preview_end)
    try:
        slot=action.slots.new(id_type='OBJECT',name=rig.name)
        layer=action.layers.new('Snowdrop samples')
        strip=layer.strips.new(type='KEYFRAME')
        bag=strip.channelbag(slot,ensure=True)
        for i,b in enumerate(controls):
            pb=rig.pose.bones[b.name]
            for prop,first,size in (('location',0,3),('rotation_quaternion',3,4),('scale',7,3)):
                for j in range(size):
                    vals=data[:,i,first+j]
                    fc=bag.fcurves.new(pb.path_from_id(prop),index=j)
                    indices=[0,len(times)-1] if len(times)>1 and np.all(vals==vals[0]) else list(range(len(times)))
                    fc.keyframe_points.add(len(indices))
                    fc.keyframe_points.foreach_set('co',np.column_stack((times[indices],vals[indices])).astype(np.float32).ravel())
                    for key in fc.keyframe_points:key.interpolation='LINEAR'
                    fc.extrapolation='CONSTANT';fc.update()
        action.use_fake_user=True
        action['snowdrop_bake_identity']=identity
        action['source_path']=str(path);action['source_sha256']=hashlib.sha256(raw).hexdigest()
        action['source_axis_convention']=axis_convention(raw_axes,legacy_axes)
        action['source_scale_inheritance']=rig.get('source_scale_inheritance','FULL')
        action['source_rate']=clip.rate;action['source_samples']=clip.frames
        action['source_duration']=clip.duration;action['source_scene_fps']=fps
        used_clip=set(plan.lookup.values())
        action['source_missing_controls']=len(plan.defaulted_target)
        action['source_binding_mode']='costume_projection' if reference_model is not None else 'identity_wrappers' if plan.binding.identity_wrappers else 'strict'
        action['source_identity_wrappers']=json.dumps(plan.binding.identity_wrappers)
        action['source_defaulted_controls']=json.dumps(plan.defaulted_target)
        action['source_ignored_clip_controls']=json.dumps([name for i,name in enumerate(clip.names) if i not in used_clip])
        if reference_model is not None:
            action['source_reference_model']=str(reference_path)
            action['source_reference_model_sha256']=hashlib.sha256(reference_raw).hexdigest()
            action['source_reference_excluded_controls']=json.dumps(plan.excluded_reference)
        action['source_root_motion']='Retained in source root channels; not extracted'
        action['source_interpolation']='Linear baked channel curves; native ACL subframe parity unverified'
        from .blender_animation_source import import_animation_source
        source_text=import_animation_source(path,raw=raw)
        action['snowdrop_source_animation_text']=source_text.name
        if activate:
            ad=rig.animation_data_create();ad.action=action;ad.action_slot=slot
            context.view_layer.update()
            if fit_range:
                scene.frame_start=math.floor(times[0]);scene.frame_end=math.ceil(times[-1])
                if scene.use_preview_range:
                    scene.frame_preview_start=math.floor(times[0]);scene.frame_preview_end=math.ceil(times[-1])
                scene.frame_set(math.floor(times[0]),subframe=times[0]-math.floor(times[0]))
        return action
    except Exception:
        if activate and rig.animation_data and rig.animation_data.action==action:
            rig.animation_data.action=old_action
            if old_action is not None and old_slot is not None:rig.animation_data.action_slot=old_slot
        if fit_range and activate:
            scene.frame_start,scene.frame_end=old_range[:2]
            scene.frame_preview_start,scene.frame_preview_end=old_range[4:]
            scene.frame_set(old_range[2],subframe=old_range[3])
        bpy.data.actions.remove(action,do_unlink=True)
        if source_text is not None:bpy.data.texts.remove(source_text)
        raise


class IMPORT_SCENE_OT_snowdrop_action(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.snowdrop_action';bl_label='Import Snowdrop Animation';bl_options={'REGISTER','UNDO'}
    filename_ext='.anim';filter_glob:StringProperty(default='*.anim',options={'HIDDEN'})
    start:FloatProperty(name='Start frame',default=1.)
    activate:BoolProperty(name='Activate Action',default=True)
    fit_range:BoolProperty(name='Fit scene range to Action',description='Set playback range and move playhead to imported start when activating',default=False)
    reference_model:StringProperty(name='Reference MMB override (optional)',description='Only used when direct binding fails; leave blank for automatic lookup',subtype='FILE_PATH')

    def draw(self,context):
        self.layout.prop(self,'start')
        self.layout.prop(self,'activate')
        if self.activate:self.layout.prop(self,'fit_range')
        self.layout.label(text='Direct or reference-checked costume binding is automatic.')
        self.layout.prop(self,'reference_model')
    @classmethod
    def poll(cls,context):
        error=animation_target_error(active_rig(context))
        if error:
            cls.poll_message_set(error)
            return False
        return True
    def execute(self,context):
        try:
            rig=active_rig(context)
            rig_controls(rig)
            def resolve():
                if self.reference_model:
                    path=Path(bpy.path.abspath(self.reference_model))
                    return str(path),path.read_bytes()
                return automatic_reference(rig,self.filepath)
            action=import_action(context,rig,self.filepath,start=self.start,activate=self.activate,reference_resolver=resolve,fit_range=self.fit_range)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        self.report({'INFO'},f'Imported {action.name}: {action["source_samples"]} samples; {action["source_missing_controls"]} controls at defaults')
        return {'FINISHED'}
