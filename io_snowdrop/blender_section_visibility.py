"""Manual section controls and source evidence for an imported assembly."""
import json
import bpy
from bpy.props import StringProperty
from .blender_action import active_rig

KEY='snowdrop_section_evidence'


def section_objects(context):
    rig=active_rig(context)
    if rig is None:return []
    return sorted((o for o in rig.children if o.type=='MESH' and KEY in o
                   and context.view_layer.objects.get(o.name)==o),
                  key=lambda o:(str(o.get('source_mesh','')).casefold(),o.name))


def read_evidence(obj):
    try:
        data=json.loads(obj[KEY])
        if data.get('schema')=='snowdrop.section-evidence/1':return data
    except (ValueError,TypeError,AttributeError,KeyError):pass
    return {}


class SNOWDROP_OT_section_view(bpy.types.Operator):
    bl_idname='snowdrop.section_view'
    bl_label='Toggle section in current view layer'
    bl_description='Manual preview only; does not evaluate native visibility or change render state'
    bl_options={'UNDO'}
    object_name:StringProperty(options={'HIDDEN'})

    def execute(self,context):
        obj=context.view_layer.objects.get(self.object_name)
        if obj is None or obj not in section_objects(context):
            self.report({'ERROR'},'Select the owning imported character')
            return {'CANCELLED'}
        obj.hide_set(not obj.hide_get(view_layer=context.view_layer),view_layer=context.view_layer)
        return {'FINISHED'}


class SNOWDROP_PT_section_visibility(bpy.types.Panel):
    bl_label='Snowdrop Mesh Sections'
    bl_space_type='PROPERTIES'
    bl_region_type='WINDOW'
    bl_context='object'

    @classmethod
    def poll(cls,context):
        return bool(section_objects(context))

    def draw(self,context):
        layout=self.layout
        layout.label(text='Manual preview — native visibility not evaluated.',icon='INFO')
        layout.label(text='Section / evidence / viewport / render hide')
        objects=section_objects(context)
        for obj in objects[:128]:
            evidence=read_evidence(obj)
            row=layout.row(align=True)
            row.label(text=str(obj.get('source_mesh',obj.name)))
            row.label(text={'candidate_visibility':'Review',
                            'referenced_no_recognized_visibility':'Referenced',
                            'literal_visibility':'Literal (raw)',
                            'unknown_graph_evidence':'No evidence',
                            'unreferenced_in_selected_graphs':'No target'}.get(evidence.get('status'),'Unknown'))
            button=row.row(align=True);button.enabled=not obj.hide_viewport
            button.operator('snowdrop.section_view',text='',
                icon='HIDE_ON' if obj.hide_get(view_layer=context.view_layer) else 'HIDE_OFF').object_name=obj.name
            row.prop(obj,'hide_render',text='')
        if len(objects)>128:layout.label(text='First 128 sections; use Outliner for the remainder.')
        obj=context.active_object
        if obj is not None and obj in objects:
            evidence=read_evidence(obj)
            box=layout.box();box.label(text='Selected section: '+str(obj.get('source_mesh',obj.name)))
            targets=evidence.get('targets',[])
            box.label(text=f'{len(targets)} exact source target(s)')
            for t in targets[:4]:
                box.label(text=t['source_graph'].rsplit('/',1)[-1]+' / node '+str(t['node']))
                for name in t.get('visibility_fields',[])[:4]:box.label(text='Field: '+name)
                trace=t.get('visibility_trace',{})
                kind=trace.get('kind')
                if kind=='declared_input':box.label(text='Input: '+trace['input_name'])
                elif kind=='literal_bool':box.label(text='Raw bool token: '+str(trace['token']))
                elif kind=='skeleton_prop':
                    box.label(text='Controlling bone: '+str(trace['bone'].get('value','unresolved')))
                    box.label(text='Allow: '+str(trace['allow'].get('input_name',trace['allow']['kind'])))
                elif kind:box.label(text='Pin 0 route: '+kind)
            if len(targets)>4:box.label(text='Additional targets retained in object source evidence.')


CLASSES=(SNOWDROP_OT_section_view,SNOWDROP_PT_section_visibility)

def register():
    for cls in CLASSES:bpy.utils.register_class(cls)

def unregister():
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
