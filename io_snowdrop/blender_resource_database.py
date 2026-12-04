"""Read-only source records from the shared database; no native conversion."""
import json
from pathlib import Path, PurePosixPath
import bpy
from bpy.props import StringProperty, EnumProperty
from bpy_extras.io_utils import ImportHelper
from .resource_database import ResourceDatabase


def import_database_record(filename, resource_path, kind='source'):
    with ResourceDatabase(filename,readonly=True) as db:
        resolution=db.resolve(resource_path)
        if resolution['status']!='exact':
            raise ValueError('Resource not found by exact native path: '+resource_path)
        views=db.representations(resource_path)
        selected=next((r for r in views if r['kind']==kind),None)
        if selected is None:raise ValueError('Selected representation is not stored in database')
        db.raw(resource_path,kind)  # Verify integrity before publishing reference.
        row={'schema':'snowdrop.database.reference/1','database':str(Path(filename).resolve()),
             'dataset':db.dataset,'path':resource_path,'representation':selected,
             'document':db.document(resource_path,kind),'outgoing':db.outgoing(resource_path,kind),
             'incoming':db.incoming(resource_path)}
    payload=json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    txt=bpy.data.texts.new(PurePosixPath(resource_path).name+' | database source.json')
    try:
        txt.write(payload);txt.use_fake_user=True
        txt['snowdrop_source_schema']=row['schema']
        txt['snowdrop_database_path']=row['database']
        txt['snowdrop_resource_path']=resource_path
        txt['snowdrop_source_sha256']=selected['sha256']
        return txt
    except Exception:
        bpy.data.texts.remove(txt);raise


class IMPORT_SCENE_OT_snowdrop_database_record(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.snowdrop_database_record'
    bl_label='Import Snowdrop Database Record'
    bl_options={'REGISTER','UNDO'}
    filename_ext='.sqlite3'
    filter_glob:StringProperty(default='*.sqlite3;*.db',options={'HIDDEN'})
    resource_path:StringProperty(name='Exact native resource path')
    representation:EnumProperty(name='Representation',items=[
        ('source','Original source','Original extracted bytes'),
        ('dds_top','Top mip DDS','Reconstructed top mip DDS'),
        ('dds_full','Full mip DDS','Reconstructed mip chain'),
        ('png_top','PNG','Converted top mip PNG')],default='source')

    def execute(self,context):
        try:txt=import_database_record(self.filepath,self.resource_path,self.representation)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        self.report({'INFO'},'Imported '+txt.name);return {'FINISHED'}
