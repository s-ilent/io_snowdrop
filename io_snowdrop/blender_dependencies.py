"""Source-only graph import; no mesh, rig, shader or Action conversion."""
import json
from pathlib import Path
import bpy
from bpy.props import StringProperty
from bpy_extras.io_utils import ImportHelper
from .dependencies import discover, local_resolver


def capture_local(path, resource_root):
    root = Path(resource_root).resolve()
    path = Path(path).resolve()
    if not root.is_dir() or not path.is_relative_to(root):
        raise ValueError('Select the extracted resource root containing the graph')
    key = path.relative_to(root).as_posix()
    return discover(key, path, local_resolver(root))


def persist(snapshot, name):
    payload = json.dumps(snapshot, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    txt = bpy.data.texts.new(name + ' | dependency source.json')
    try:
        txt.write(payload)
        txt.use_fake_user = True
        txt['snowdrop_source_schema'] = snapshot['schema']
        txt['snowdrop_source_root'] = snapshot['root']
        return txt
    except Exception:
        bpy.data.texts.remove(txt)
        raise


class IMPORT_SCENE_OT_snowdrop_graph_source(bpy.types.Operator, ImportHelper):
    bl_idname = 'import_scene.snowdrop_graph_source'
    bl_label = 'Import Snowdrop Graph Source'
    bl_options = {'REGISTER', 'UNDO'}
    filter_glob: StringProperty(default='*.mcompoundnode;*.mshadergraph;*.mgraphobject;*.mlayer;*.manimsys;*.manimsubsys', options={'HIDDEN'})
    resource_root: StringProperty(name='Extracted resource root', subtype='DIR_PATH')
    def execute(self, context):
        try:
            if not self.resource_root:
                raise ValueError('Select an extracted resource root')
            snapshot = capture_local(self.filepath, bpy.path.abspath(self.resource_root))
            txt = persist(snapshot, Path(self.filepath).name)
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        unresolved = sum(r['status'] not in ('decoded', 'available_manifest_only') for r in snapshot['resources'].values())
        self.report({'WARNING'} if unresolved else {'INFO'},
                    f'Archived {txt.name}: {len(snapshot["resources"])} resources, {unresolved} unresolved')
        return {'FINISHED'}
