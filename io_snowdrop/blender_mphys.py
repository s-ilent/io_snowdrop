"""Source-only PHYS ingestion; no rigid bodies, mesh generation or Havok execution."""
import json
from pathlib import Path
import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from .mphys import capture


def import_physics_source(path):
    path=Path(path);row=capture(path.read_bytes());row['path']=str(path)
    payload=json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    txt=bpy.data.texts.new(path.name+' | physics source.json')
    try:
        txt.write(payload);txt.use_fake_user=True
        txt['snowdrop_source_schema']=row['schema']
        txt['snowdrop_source_status']=row['status']
        txt['snowdrop_source_sha256']=row['sha256']
        return txt
    except Exception:
        bpy.data.texts.remove(txt);raise


class IMPORT_SCENE_OT_snowdrop_physics_source(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.snowdrop_physics_source'
    bl_label='Import Snowdrop Physics Source'
    bl_options={'REGISTER','UNDO'}
    filename_ext='.mphys'
    filter_glob:StringProperty(default='*.mphys',options={'HIDDEN'})
    def execute(self,context):
        try:txt=import_physics_source(self.filepath)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        status=txt['snowdrop_source_status']
        self.report({'INFO'} if status=='envelope_decoded' else {'WARNING'},f'Archived {txt.name}: {status}')
        return {'FINISHED'}
