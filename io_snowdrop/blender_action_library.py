"""Explicit selection of previously baked Actions for the active source rig."""
import math
import bpy
from bpy.props import BoolProperty, CollectionProperty, IntProperty, StringProperty
from .blender_action import active_rig, animation_target_error, rig_bake_identity
from .mmb24 import require


def matching_actions(rig):
    identity=rig_bake_identity(rig)
    return sorted((a for a in bpy.data.actions
                   if a.get('snowdrop_bake_identity')==identity),
                  key=lambda a:(a.name.casefold(),a.name))


def checked_slot(rig,action,identity=None):
    require(action.get('snowdrop_bake_identity')==(identity or rig_bake_identity(rig)),
            'Action has a different or unverified bake identity; reimport the source clip')
    require(len(action.slots)==1,'Action must contain exactly one baked slot')
    slot=action.slots[0]
    require(slot.target_id_type=='OBJECT','Action slot is not an object slot')
    return slot


def activate_baked_action(context,rig,action,*,fit_range=False):
    slot=checked_slot(rig,action)
    scene=context.scene
    fps=scene.render.fps/scene.render.fps_base
    require(abs(float(action.get('source_scene_fps',0))-fps)<1e-6,
            'Scene FPS differs from the baked Action; reimport at the current FPS')
    ad=rig.animation_data
    if ad is not None:
        require(not ad.use_tweak_mode and not any(not t.mute for t in ad.nla_tracks),
                'Deactivate NLA/tweak mode before activating a Snowdrop Action')
        require(ad.action_blend_type=='REPLACE' and abs(ad.action_influence-1)<1e-6,
                'Use full Replace action influence before activating a Snowdrop Action')
    first,last=map(float,action.frame_range)
    if fit_range:
        require(math.isfinite(first) and math.isfinite(last) and
                0<=math.floor(first)<=math.ceil(last)<=1048574,
                'Action range outside supported scene frame limits')
    old_action=ad.action if ad else None
    old_slot=ad.action_slot if ad else None
    old_range=(scene.frame_start,scene.frame_end,scene.frame_current,
               scene.frame_subframe,scene.frame_preview_start,scene.frame_preview_end)
    try:
        ad=rig.animation_data_create()
        ad.action=action
        ad.action_slot=slot
        context.view_layer.update()
        if fit_range:
            scene.frame_start=math.floor(first)
            scene.frame_end=math.ceil(last)
            if scene.use_preview_range:
                scene.frame_preview_start=math.floor(first)
                scene.frame_preview_end=math.ceil(last)
            scene.frame_set(math.floor(first),subframe=first-math.floor(first))
    except Exception:
        if rig.animation_data:
            rig.animation_data.action=old_action
            if old_action is not None and old_slot is not None:
                rig.animation_data.action_slot=old_slot
        if fit_range:
            scene.frame_start,scene.frame_end=old_range[:2]
            scene.frame_preview_start,scene.frame_preview_end=old_range[4:]
            scene.frame_set(old_range[2],subframe=old_range[3])
        raise


class SNOWDROP_PG_action_item(bpy.types.PropertyGroup):
    name: StringProperty()
    detail: StringProperty()


class SNOWDROP_UL_baked_actions(bpy.types.UIList):
    def draw_item(self,context,layout,data,item,icon,active_data,active_propname,index=0,flt_flag=0):
        row=layout.row()
        row.label(text=item.name,icon='ACTION')
        row.label(text=item.detail)


class SNOWDROP_OT_action_library(bpy.types.Operator):
    bl_idname='snowdrop.action_library'
    bl_label='Snowdrop Action Library'
    bl_options={'REGISTER','UNDO'}
    items: CollectionProperty(type=SNOWDROP_PG_action_item)
    index: IntProperty(default=0,min=0)
    fit_range: BoolProperty(name='Fit scene range to Action',default=False)
    target_name: StringProperty(options={'HIDDEN'})

    @classmethod
    def poll(cls,context):
        error=animation_target_error(active_rig(context))
        if error:
            cls.poll_message_set(error)
            return False
        return True

    def invoke(self,context,event):
        rig=active_rig(context)
        try:
            actions=matching_actions(rig)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.target_name=rig.name
        self.items.clear()
        self.index=0
        current=rig.animation_data.action if rig.animation_data else None
        for i,action in enumerate(actions):
            item=self.items.add()
            item.name=action.name
            item.detail=f"{action.get('source_samples',0)} samples · {action.get('source_scene_fps',0):g} fps"
            if action==current:self.index=i
        return context.window_manager.invoke_props_dialog(self,width=650,confirm_text='Activate')

    def draw(self,context):
        self.layout.label(text='Target: '+self.target_name)
        if not self.items:
            self.layout.label(text='No Actions with a verified matching bake identity.',icon='INFO')
            self.layout.label(text='Reimport older Snowdrop clips to register them.')
        else:
            self.layout.template_list('SNOWDROP_UL_baked_actions','actions',self,'items',self,'index',rows=8)
            self.layout.prop(self,'fit_range')
        self.layout.label(text='Only Actions baked for this exact rig layout are listed.')

    def execute(self,context):
        try:
            rig=active_rig(context)
            require(rig is not None and rig.name==self.target_name,'Animation target changed; reopen library')
            require(0<=self.index<len(self.items),'Choose an imported Action')
            action=bpy.data.actions.get(self.items[self.index].name)
            require(action is not None,'Action no longer exists')
            activate_baked_action(context,rig,action,fit_range=self.fit_range)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},'Activated '+action.name)
        return {'FINISHED'}


CLASSES=(SNOWDROP_PG_action_item,SNOWDROP_UL_baked_actions,SNOWDROP_OT_action_library)

def register():
    for cls in CLASSES:bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
