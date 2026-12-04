"""Persist ANIM source independently of armatures and Actions."""
import json
from pathlib import Path
import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from .animation_source import capture


def import_animation_source(path, *, raw=None):
    path = Path(path)
    source = capture(path.read_bytes() if raw is None else raw)
    source['path'] = str(path)
    payload = json.dumps(source, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    txt = bpy.data.texts.new(path.name + ' | ANIM source.json')
    try:
        txt.write(payload)
        txt.use_fake_user = True
        txt['snowdrop_source_schema'] = source['schema']
        txt['snowdrop_source_status'] = source['status']
        txt['snowdrop_source_sha256'] = source['sha256']
        return txt
    except Exception:
        bpy.data.texts.remove(txt)
        raise


class IMPORT_SCENE_OT_snowdrop_animation_source(bpy.types.Operator, ImportHelper):
    bl_idname = 'import_scene.snowdrop_animation_source'
    bl_label = 'Import Snowdrop Animation Source'
    bl_options = {'REGISTER', 'UNDO'}
    filename_ext = '.anim'
    filter_glob: StringProperty(default='*.anim', options={'HIDDEN'})

    def execute(self, context):
        try:
            txt = import_animation_source(self.filepath)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        status = txt['snowdrop_source_status']
        self.report({'INFO'} if status == 'acl_decoded' else {'WARNING'},
                    f'Archived {txt.name}: {status}')
        return {'FINISHED'}
