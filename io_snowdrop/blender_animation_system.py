"""Independent animation-system and SANI source imports."""
import json
from pathlib import Path
import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from .animation_system import capture as capture_graph
from .serveranim import capture as capture_sani


def import_animation_system_source(path):
    path=Path(path)
    capture=capture_sani if path.suffix.lower()=='.serveranim' else capture_graph
    row=capture(path.read_bytes());row['path']=str(path)
    payload=json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    txt=bpy.data.texts.new(path.name+' | animation system source.json')
    try:
        txt.write(payload);txt.use_fake_user=True
        txt['snowdrop_source_schema']=row['schema']
        txt['snowdrop_source_status']=row['status']
        txt['snowdrop_source_sha256']=row['sha256']
        return txt
    except Exception:
        bpy.data.texts.remove(txt);raise


class IMPORT_SCENE_OT_snowdrop_animation_system_source(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.snowdrop_animation_system_source'
    bl_label='Import Snowdrop Animation System Source'
    bl_options={'REGISTER','UNDO'}
    filter_glob:StringProperty(default='*.manimsys;*.manimsubsys;*.serveranim',options={'HIDDEN'})
    def execute(self,context):
        try:txt=import_animation_system_source(self.filepath)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        status=txt['snowdrop_source_status']
        self.report({'INFO'} if status in ('decoded','graph_indexed') else {'WARNING'},f'Archived {txt.name}: {status}')
        return {'FINISHED'}
