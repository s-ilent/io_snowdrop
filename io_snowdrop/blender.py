"""Native Blender mesh, neutral bind-space rig, morph and material adapter."""
import json
from pathlib import Path
import bpy
from bpy.props import BoolProperty, CollectionProperty, IntProperty, StringProperty, EnumProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix, Vector
from .mmb24 import decode, FormatError, require
from .rig import rest_frames,names_for,shared_skeleton,merged_auxiliary,auxiliary_inverse_binds
from .assembly import assemble
from .presentation import blender_uv,blender_tangent,bone_categories,alternate_sections,TextureLookup


def material_for(mesh, lookup, roles, created, images, warnings, image_cache, pack_textures):
    mat=bpy.data.materials.new(mesh.name); created.append(mat); mat.use_nodes=True
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=.5
    tree=mat.node_tree
    if 'base_tint' in roles:
        tint=roles['base_tint']
        require(isinstance(tint,list) and len(tint)==4 and all(isinstance(v,(float,int)) and 0<=v<=1 for v in tint),'invalid base_tint')
        shader.inputs['Base Color'].default_value=tint
    uv=tree.nodes.new('ShaderNodeUVMap');uv.uv_map='UV0';uv.location=(-800,0)
    raw_roles=('packed_normal','packed_material','iris_offset')
    for role,filename in roles.items():
        if role not in ('base_color','normal','roughness','metallic','hair_alpha',*raw_roles): continue
        path=lookup.resolve(filename)
        if path is None:
            warnings.append(f'{mesh.name}: missing/ambiguous {filename}');continue
        color_space='sRGB' if role=='base_color' else 'Non-Color'
        cache_key=(path,color_space)
        image=image_cache.get(cache_key)
        if image is None:
            try: image=bpy.data.images.load(str(path),check_existing=False)
            except RuntimeError as exc: warnings.append(str(exc));continue
            images.append(image);image.colorspace_settings.name=color_space
            if role!='base_color': image.alpha_mode='CHANNEL_PACKED'
            if pack_textures: image.pack()
            image_cache[cache_key]=image
        tex=tree.nodes.new('ShaderNodeTexImage');tex.image=image;tex.label=role;tex.location=(-550,-300*len([n for n in tree.nodes if n.type=='TEX_IMAGE']))
        tree.links.new(uv.outputs['UV'],tex.inputs['Vector'])
        if role in raw_roles: continue
        if role=='hair_alpha':
            tree.links.new(tex.outputs['Alpha'],shader.inputs['Alpha']);mat.surface_render_method='DITHERED'
            mat['snowdrop_hair_preview']='Provisional alpha mask and tint; original hair shader not reconstructed'
        elif role=='normal':
            norm=tree.nodes.new('ShaderNodeNormalMap');norm.uv_map='UV0';tree.links.new(tex.outputs['Color'],norm.inputs['Color']);tree.links.new(norm.outputs['Normal'],shader.inputs['Normal'])
        else:tree.links.new(tex.outputs['Color'],shader.inputs[{'base_color':'Base Color','roughness':'Roughness','metallic':'Metallic'}[role]])
    return mat


def import_models(context, paths, lod=0, morphs=True, textures='', raw_axes=False, deduplicate=True, show_alternates=False, pack_textures=False, lod_mode='logical'):
    decoded=[]; lod_selection=[]
    for p in paths:
        p=Path(p); selection=[]
        decoded.append((p,*decode(p.read_bytes(),lod,source_name=str(p),lod_mode=lod_mode,selection=selection)))
        lod_selection.append({'path':str(p),'sections':selection})
    bones=shared_skeleton(decoded)
    all_meshes=[m for _,_,_,meshes in decoded for m in meshes]
    require(bool(all_meshes),'No mesh sections mapped at the requested LOD')
    auxiliary=merged_auxiliary(decoded)
    frames,exact,default,binds=rest_frames(bones,all_meshes); names=names_for(bones)
    root=Path(textures) if textures else decoded[0][0].parent
    require(root.is_dir(),'texture root does not exist'); mapfile=root/'snowdrop_materials.json'
    mapping=json.loads(mapfile.read_text(encoding='utf-8')) if mapfile.is_file() else {}
    sections=assemble(decoded,mapping,deduplicate)
    lookup=TextureLookup(root); image_cache={}
    alternates=alternate_sections(sections)
    categories=bone_categories(bones)
    axis=Matrix.Identity(3) if raw_axes else Matrix(((1,0,0),(0,0,-1),(0,1,0)))
    basis=axis.to_4x4(); mats=[basis@Matrix(x)@basis.inverted() for x in frames]
    scene=context.scene; col=bpy.data.collections.new(decoded[0][0].stem);scene.collection.children.link(col)
    objects=[]; mesh_data=[]; arms=[]; materials=[]; images=[]; warnings=[]
    active=context.view_layer.objects.active; selected=list(context.selected_objects)
    try:
        arm=bpy.data.armatures.new(col.name+'_Rig');arms.append(arm);rig=bpy.data.objects.new(arm.name,arm);objects.append(rig);col.objects.link(rig);rig.show_in_front=True;arm.display_type='STICK'
        for obj in selected: obj.select_set(False)
        rig.select_set(True);context.view_layer.objects.active=rig;bpy.ops.object.mode_set(mode='EDIT')
        children=[[] for b in bones]
        for i,b in enumerate(bones):
            if b.parent>=0:children[b.parent].append(i)
        edits=[]
        for i,m in enumerate(mats):
            e=arm.edit_bones.new(names[i]);edits.append(e); require(e.name==names[i],'bone name collision')
            d=[(mats[j].translation-m.translation).length for j in children[i]]
            if bones[i].parent>=0:d.append((mats[bones[i].parent].translation-m.translation).length)
            e.head=m.translation;e.tail=e.head+Vector((0,.05,0));e.matrix=m;e.length=max(.002,min((x for x in d if x>1e-6),default=.05))
        for i,b in enumerate(bones):
            if b.parent>=0:edits[i].parent=edits[b.parent]
        bpy.ops.object.mode_set(mode='OBJECT')
        for i,b in enumerate(bones):
            bone=arm.bones[names[i]];bone['source_index']=i;bone['source_name']=b.name;bone['source_local_matrix']=list(b.matrix);bone['source_bind_global']=[v for row in exact[i] for v in row]
            bone['source_reference_global']=[v for row in default[i] for v in row]
            if i in binds:bone['source_inverse_bind']=[v for row in binds[i] for v in row]
            if i not in binds and i in auxiliary:bone['source_auxiliary_inverse']=[v for row in auxiliary[i] for v in row]
        collections={}
        for i,category in enumerate(categories):
            if category not in collections:
                collections[category]=arm.collections.new(category)
            collections[category].assign(arm.bones[names[i]])
        for category,collection in collections.items():
            collection.is_visible=category not in ('Correctives','Technical')
        rig['snowdrop_rig_mode']='Neutral bind-space rig; affine scale/shear retained as metadata, not Blender rest transforms'
        for section in sections:
                path,m=section.path,section.mesh
                mesh=bpy.data.meshes.new(m.name);mesh_data.append(mesh);positions=[axis@Vector(v) for v in m.positions];mesh.from_pydata(positions,[],m.triangles);require(not mesh.validate(),'Blender changed source topology');mesh.update()
                obj=bpy.data.objects.new(m.name,mesh);objects.append(obj);col.objects.link(obj);obj.parent=rig;obj['source_path']=str(path);obj['source_paths']=json.dumps([str(p) for p in section.sources]);obj['source_mesh']=m.name;obj['source_lod']=m.metadata['lod']
                for i,uv in enumerate(m.uv_layers):
                    corrected=blender_uv(uv)
                    layer=mesh.uv_layers.new(name=f'UV{i}')
                    layer.data.foreach_set('uv',[v for loop in mesh.loops for v in corrected[loop.vertex_index]])
                mesh.uv_layers.active=mesh.uv_layers['UV0']
                mesh.uv_layers['UV0'].active_render=True
                for poly in mesh.polygons:poly.use_smooth=True
                mesh.normals_split_custom_set_from_vertices([axis@Vector(v) for v in m.normals])
                tangents=[blender_tangent(t,raw_axes) for t in m.tangents]
                a=mesh.attributes.new('snowdrop_tangent','FLOAT_VECTOR','POINT');a.data.foreach_set('vector',[v for t in tangents for v in t[:3]])
                a=mesh.attributes.new('snowdrop_bitangent_sign','FLOAT','POINT');a.data.foreach_set('value',[t[3] for t in tangents])
                if m.colors:
                    a=mesh.color_attributes.new(name='Color0',type='FLOAT_COLOR',domain='POINT');a.data.foreach_set('color',[v for c in m.colors for v in c])
                groups={}
                for vi,row in enumerate(m.weights):
                    for bi,w in row:
                        if bi not in groups:groups[bi]=obj.vertex_groups.new(name=names[bi])
                        groups[bi].add([vi],w,'REPLACE')
                if morphs and m.morphs:
                    obj.shape_key_add(name='Basis',from_mix=False)
                    for name,deltas in m.morphs.items():
                        key=obj.shape_key_add(name=name,from_mix=False);key.data.foreach_set('co',[v for p,d in zip(positions,deltas) for v in p+axis@Vector(d)])
                    obj['snowdrop_morph_mode']='Experimental direct half4 XYZ delta; corrective driver graph not reconstructed'
                mod=obj.modifiers.new('Snowdrop skin','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=False
                mesh.materials.append(material_for(m,lookup,section.roles,materials,images,warnings,image_cache,pack_textures))
                if id(section) in alternates:
                    obj['snowdrop_alternate_geometry']='Helicopter mode'
                    context.view_layer.update()
                    obj.hide_set(not show_alternates);obj.hide_render=not show_alternates
        col['source_auxiliary_tables']=json.dumps([{'path':str(p),'inverse_transforms':{str(i):m for i,m in auxiliary_inverse_binds(bs,aux).items()}} for p,bs,aux,_ in decoded])
        col['source_lod_mode']=lod_mode;col['source_requested_lod']=lod
        col['source_lod_selection']=json.dumps(lod_selection)
        col['source_material_warnings']=json.dumps(warnings)
        context.view_layer.update(); return col,rig,warnings
    except Exception:
        if context.object and context.object.mode=='EDIT':bpy.ops.object.mode_set(mode='OBJECT')
        for o in objects:bpy.data.objects.remove(o,do_unlink=True)
        for m in mesh_data:bpy.data.meshes.remove(m)
        for a in arms:bpy.data.armatures.remove(a)
        for m in materials:bpy.data.materials.remove(m)
        for i in images:
            if not i.users:bpy.data.images.remove(i)
        bpy.data.collections.remove(col);raise
    finally:
        for obj in context.selected_objects:obj.select_set(False)
        for obj in selected:obj.select_set(True)
        context.view_layer.objects.active=active


class IMPORT_SCENE_OT_snowdrop(bpy.types.Operator,ImportHelper):
    bl_idname='import_scene.snowdrop_character';bl_label='Import Snowdrop Character';bl_options={'REGISTER','UNDO'}
    filename_ext='.mmb';filter_glob:StringProperty(default='*.mmb',options={'HIDDEN'})
    files:CollectionProperty(type=bpy.types.OperatorFileListElement);directory:StringProperty(subtype='DIR_PATH')
    lod_mode:EnumProperty(name='LOD selection',items=[('logical','Logical','Use each mesh packed logical LOD map'),('physical','Physical','Select a physical record, clamping shorter sections')],default='logical')
    lod:IntProperty(name='LOD',default=0,min=0,max=7)
    morphs:BoolProperty(name='Experimental morph targets',default=True)
    deduplicate:BoolProperty(name='Deduplicate identical sections',default=True)
    show_alternates:BoolProperty(name='Show helicopter alternatives',default=False)
    pack_textures:BoolProperty(name='Pack textures into blend',default=False)
    raw_axes:BoolProperty(name='Keep source axes',default=False)
    textures:StringProperty(name='Texture directory',subtype='DIR_PATH')
    def execute(self,context):
        paths=[Path(self.directory)/f.name for f in self.files] or [Path(self.filepath)]
        try:col,rig,warnings=import_models(context,paths,self.lod,self.morphs,bpy.path.abspath(self.textures) if self.textures else '',self.raw_axes,self.deduplicate,self.show_alternates,self.pack_textures,self.lod_mode)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        for obj in context.selected_objects: obj.select_set(False)
        rig.select_set(True);context.view_layer.objects.active=rig
        self.report({'WARNING'},f'Experimental bind-space rig and morphs; {len(warnings)} material warnings');return {'FINISHED'}

def menu(self,context):self.layout.operator(IMPORT_SCENE_OT_snowdrop.bl_idname,text='Snowdrop Character (.mmb)')
def register():bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop);bpy.types.TOPBAR_MT_file_import.append(menu)
def unregister():bpy.types.TOPBAR_MT_file_import.remove(menu);bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop)
