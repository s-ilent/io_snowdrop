"""Native Blender mesh, neutral bind-space rig, morph and material adapter."""
import json
import math
from pathlib import Path
import bpy
from .jsontext import json_text
from bpy.props import BoolProperty, CollectionProperty, IntProperty, FloatProperty, StringProperty, EnumProperty
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix, Vector
from .mmb24 import decode, FormatError, require
from .rig import rest_frames,names_for,shared_skeleton,merged_auxiliary,auxiliary_inverse_binds,source_globals
from .assembly import assemble
from .presentation import blender_uv,blender_tangent,blender_triangles,bone_categories,alternate_sections,TextureLookup
from .coordinates import axis_matrix, axis_convention
from .topology import reconstruct, tangent_correction
from .blender_rig_precision import create_edit_bones, initialize_affine_pose


def material_for(mesh, lookup, roles, created, images, warnings, image_cache, pack_textures, *, correct_tangents=False, eye_parallax_scale=0.):
    mat=bpy.data.materials.new(mesh.name); created.append(mat); mat.use_nodes=True
    shader=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=.5
    tree=mat.node_tree
    from .blender_material_layout import snapshot,mark,layout_material,ROLE_STAGES
    if 'base_tint' in roles:
        tint=roles['base_tint']
        require(isinstance(tint,list) and len(tint)==4 and all(isinstance(v,(float,int)) and 0<=v<=1 for v in tint),'invalid base_tint')
        shader.inputs['Base Color'].default_value=tint
    uv=tree.nodes.new('ShaderNodeUVMap');uv.uv_map='UV0';uv.location=(-800,0)
    native=roles.get('native_material')
    if native:mat['snowdrop_native_material']=json.dumps(native,allow_nan=False)
    raw_roles=('packed_normal','packed_material','iris_offset','hair_direction','hair_ao','native_height')
    native_roles=('native_normal','native_hair')
    packed_role='native_normal' if 'native_normal' in roles else 'packed_normal'
    hair_uv=uv.outputs['UV']
    if native and 'hair_surface' in native:
        transform=roles.get('hair_uv_transform')
        if transform is None:warnings.append(f'{mesh.name}: dynamic/unresolved native hair UV transform; preview uses UV0')
        elif transform!=((1.,1.),(0.,0.)):
            before=snapshot(tree)
            tiling,offset=transform
            mul=tree.nodes.new('ShaderNodeVectorMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=(*tiling,1.)
            add=tree.nodes.new('ShaderNodeVectorMath');add.operation='ADD';add.inputs[1].default_value=(*offset,0.)
            tree.links.new(hair_uv,mul.inputs[0]);tree.links.new(mul.outputs['Vector'],add.inputs[0]);hair_uv=add.outputs['Vector']
            mark(tree,before,'uv')
    for role,filename in roles.items():
        if role not in ('base_color','normal','roughness','metallic','hair_alpha',*raw_roles,*native_roles) and not role.startswith('source_texture_'): continue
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
        if role=='hair_ao':
            if len(mesh.uv_layers)>1:
                uv2=tree.nodes.new('ShaderNodeUVMap');uv2.uv_map='UV1';tree.links.new(uv2.outputs['UV'],tex.inputs['Vector'])
            else:warnings.append(f'{mesh.name}: native hair AO requires second UV channel')
        elif role in ('native_hair','hair_direction'):tree.links.new(hair_uv,tex.inputs['Vector'])
        else:tree.links.new(uv.outputs['UV'],tex.inputs['Vector'])
        if role==packed_role and 'normal' not in roles:
            from .blender_native_material import native_nodes
            before=snapshot(tree);native_nodes(mat,shader,tex,role,roles,correct_tangents=correct_tangents,grouped=True)
            mark(tree,before,ROLE_STAGES[role]);continue
        if native and (role in ('native_hair','packed_material') or role=='hair_direction' and native.get('hair_surface')):
            from .blender_native_material import native_nodes
            before=snapshot(tree);native_nodes(mat,shader,tex,role,roles,correct_tangents=correct_tangents,grouped=True)
            mark(tree,before,ROLE_STAGES[role]);continue
        if role in (*raw_roles,'native_normal') or role.startswith('source_texture_'): continue
        if role=='hair_alpha':
            tree.links.new(tex.outputs['Alpha'],shader.inputs['Alpha']);mat.surface_render_method='DITHERED'
            mat['snowdrop_hair_preview']='Provisional alpha mask and tint; original hair shader not reconstructed'
        elif role=='normal':
            norm=tree.nodes.new('ShaderNodeNormalMap');norm['snowdrop_layout_stage']='normal';norm.uv_map='UV0';tree.links.new(tex.outputs['Color'],norm.inputs['Color']);tree.links.new(norm.outputs['Normal'],shader.inputs['Normal'])
        else:tree.links.new(tex.outputs['Color'],shader.inputs[{'base_color':'Base Color','roughness':'Roughness','metallic':'Metallic'}[role]])
    if native:
        from .blender_surface_preview import apply_surface_preview
        apply_surface_preview(mat,shader,roles,warnings,unit_scale=bpy.context.scene.unit_settings.scale_length,eye_parallax_scale=eye_parallax_scale,correct_tangents=correct_tangents)
    layout_material(tree)
    return mat


def store_source_tangent_correction(mesh, tangents, warnings):
    """Map source tangent coordinates onto Blender's generated corner frame.

    Store only scalar rotation/parity, not an object-space vector that would
    become stale under skinning. The Normal Map node still generates the
    deformed frame. Exact parity is established at rest corners only.
    """
    if not mesh.uv_layers or not tangents:return False
    try:
        mesh.calc_tangents(uvmap='UV0')
        values=[]; invalid=0;normals=mesh.corner_normals
        for loop,source in zip(mesh.loops,tangents):
            correction=tangent_correction(tuple(normals[loop.index].vector),
                                          source,tuple(loop.tangent),loop.bitangent_sign)
            if correction is None:
                invalid+=1;correction=(1.,0.,1.)
            values.append(correction)
    except RuntimeError as exc:
        warnings.append(f'{mesh.name}: tangent correction unavailable: {exc}')
        return False
    finally:
        mesh.free_tangents()
    if invalid:
        warnings.append(f'{mesh.name}: {invalid} corners have degenerate tangent frames; use uncorrected normal mapping there')
    attr=mesh.attributes.new('snowdrop_tangent_correction','FLOAT_VECTOR','CORNER')
    attr.data.foreach_set('vector',[v for row in values for v in row])
    return True


def import_models(context, paths, lod=0, morphs=True, textures='', raw_axes=False, deduplicate=True, show_alternates=False, pack_textures=False, lod_mode='logical', rig_mode='bind', native_graph='', native_facial=False, preview_profile='', use_legacy_preview=True, resource_root='', compatible_skeletons=False, *, reconstruct_topology=True, auto_materials=True, material_graphs=None, eye_parallax_scale=0., hierarchy_animation='', raw_correctives=True, assembly_evidence=None):
    require(math.isfinite(eye_parallax_scale) and 0<=eye_parallax_scale<=1,'invalid eye preview environment scale')
    decoded=[]; lod_selection=[]; model_sources=[]
    for p in paths:
        p=Path(p); selection=[]; source={}
        decoded.append((p,*decode(p.read_bytes(),lod,source_name=str(p),lod_mode=lod_mode,selection=selection,source=source)))
        model_sources.append((p,source))
        lod_selection.append({'path':str(p),'sections':selection})
    source_decoded=decoded;merge_report=None;rig_diagnostics=[]
    try:
        bones=shared_skeleton(decoded)
        auxiliary=merged_auxiliary(decoded)
    except FormatError:
        if not compatible_skeletons:raise
        from .skeleton_merge import merge_compatible
        bones,decoded,auxiliary,merge_report=merge_compatible(decoded,allow_unused_pose_differences=True,allow_union=True)
        rig_diagnostics.append('Compatible skeleton remap: '+merge_report['anchor'])
        if merge_report['mode']=='union':
            rig_diagnostics.append(f"Skeleton union: {merge_report['canonical_bone_count']} controls; {len(merge_report['added_bones'])} additional branches/bones")
            require(rig_mode!='bind','Skeleton union requires Source pose or Automatic rig mode')
            if rig_mode=='auto':rig_mode='affine'
        if merge_report['unused_pose_resolutions']:
            rig_diagnostics.append(f"Resolved {len(merge_report['unused_pose_resolutions'])} unused local pose conflicts from geometry-dependent owners")
            require(rig_mode!='bind','Pose variants require a source-pose rig; select Source pose or Automatic')
            if rig_mode=='auto':rig_mode='affine'
    hierarchy_report=None
    if hierarchy_animation:
        import hashlib
        from .anim_container import parse
        from .animation_hierarchy import animation_hierarchy
        require(rig_mode in ('auto','affine') and not native_facial,
                'Animation hierarchy requires full-inheritance Source pose and no experimental facial drivers')
        raw=Path(hierarchy_animation).read_bytes()
        bones,hierarchy_report=animation_hierarchy(bones,parse(raw))
        hierarchy_report.update(path=str(hierarchy_animation),sha256=hashlib.sha256(raw).hexdigest())
        rig_mode='affine'
    all_meshes=[m for _,_,_,meshes in decoded for m in meshes]
    require(bool(all_meshes),'No mesh sections mapped at the requested LOD')
    require(rig_mode in ('auto','bind','affine','affine_compensated'),'invalid rig mode')
    bind_result=None
    if rig_mode=='auto':
        if native_facial:
            rig_mode='affine'
        else:
            try:
                bind_result=rest_frames(bones,all_meshes)
                rig_mode='bind'
            except FormatError as exc:
                rig_mode='affine'
                rig_diagnostics.append('Neutral bind unavailable; using source-pose rig: '+str(exc))
    require(not native_facial or (rig_mode=='affine' and native_graph and morphs),'native facial drivers require full-inheritance source-pose rig, native visuals graph and morph targets')
    compensate_scale=rig_mode=='affine_compensated'
    names=names_for(bones);nodes=None;mesh_maps={}
    if rig_mode in ('affine','affine_compensated'):
        from .affine_rig import build_plan,evaluate
        nodes,maps,default=build_plan(bones,all_meshes,names,compensate_scale=compensate_scale)
        frames=[n.rest.tolist() for n in nodes];exact=default;binds={}
        mesh_maps={id(m):mp for m,mp in zip(all_meshes,maps)}
        expected_poses,_=evaluate(nodes)
        rig_names=[n.name for n in nodes];parents=[n.parent for n in nodes]
    else:
        frames,exact,default,binds=bind_result if bind_result is not None else rest_frames(bones,all_meshes)
        rig_names=names;parents=[b.parent for b in bones]
    reference_globals=source_globals(bones) if compensate_scale else default
    from .material_discovery import inferred_root, resolve_materials
    local_root=inferred_root([p for p,_,_,_ in decoded])
    root=Path(textures) if textures else Path(resource_root) if resource_root else local_root or decoded[0][0].parent
    require(root.is_dir(),'texture root does not exist'); mapfile=root/'snowdrop_materials.json'
    mapping=json.loads(mapfile.read_text(encoding='utf-8')) if mapfile.is_file() else {}
    from .preview_profile import load_profile, alternate_labels
    profile=load_profile(preview_profile) if preview_profile else load_profile() if use_legacy_preview and not native_graph else {}
    source_documents=None;source_diagnostics=list(rig_diagnostics);dependency_source=None
    auto_sources={};auto_provenance={}
    if native_graph:
        from .source_documents import SourceDocuments
        from .native_materials import load_materials,load_facial,native_mapping,facial_mapping
        source_documents=SourceDocuments()
        if resource_root:
            from .blender_dependencies import capture_local
            dependency_source=capture_local(native_graph,resource_root)
        try:
            records=load_materials(native_graph,sources=source_documents,diagnostics=source_diagnostics,resource_root=resource_root)
            mapping=native_mapping(decoded,records,mapping)
        except FormatError as exc:source_diagnostics.append('Material conversion: '+str(exc))
        if 'visuals' in source_documents.documents:
            try:
                facial=load_facial(native_graph,document=source_documents.documents['visuals'])
                mapping=facial_mapping(decoded,facial,mapping)
            except FormatError as exc:source_diagnostics.append('Facial binding: '+str(exc))
    elif auto_materials:
        mapping,auto_sources,auto_provenance=resolve_materials(decoded,root=resource_root or local_root,
            graph_paths=material_graphs,mapping=mapping,diagnostics=source_diagnostics)
    sections=assemble(decoded,mapping,deduplicate,profile)
    if assembly_evidence is not None:
        from .section_visibility import section_record, summarize_sections
        evidence_records=[section_record(assembly_evidence,s.sources,s.mesh.name) for s in sections]
        evidence_by_section={id(s):r for s,r in zip(sections,evidence_records)}
    lookup=TextureLookup(root,strict_resource_paths=not textures and (root/'steambot').is_dir()); image_cache={}
    alternates=alternate_labels(sections,profile)
    categories=bone_categories(bones,profile)
    axis=Matrix(axis_matrix(raw_axes))
    basis=axis.to_4x4(); mats=[basis@Matrix(x)@basis.inverted() for x in frames]
    scene=context.scene; col=bpy.data.collections.new(decoded[0][0].stem);scene.collection.children.link(col)
    objects=[]; mesh_data=[]; arms=[]; materials=[]; images=[]; texts=[]; warnings=list(source_diagnostics);material_summary=[]
    existing_groups={g.as_pointer() for g in bpy.data.node_groups}
    active=context.view_layer.objects.active; selected=list(context.selected_objects)
    try:
        arm=bpy.data.armatures.new(col.name+'_Rig');arms.append(arm);rig=bpy.data.objects.new(arm.name,arm);objects.append(rig);col.objects.link(rig);rig.show_in_front=True;arm.display_type='STICK'
        for obj in selected: obj.select_set(False)
        rig.select_set(True);context.view_layer.objects.active=rig
        create_edit_bones(rig,rig_names,mats,parents)
        if nodes is not None:
            try:
                precision=initialize_affine_pose(context,rig,nodes,mats,basis,expected_poses)
                precision['precision_retry']=False
            except FormatError as exc:
                # A different rigid display rest frame leaves the source
                # pose and palette inverse binds unchanged. Rebuild before
                # publishing any bone metadata or creating mesh objects.
                initial_error=str(exc)
                nodes,maps,default=build_plan(bones,all_meshes,names,
                    compensate_scale=compensate_scale,precision_frames=True)
                frames=[n.rest.tolist() for n in nodes];exact=default
                mesh_maps={id(m):mp for m,mp in zip(all_meshes,maps)}
                expected_poses,_=evaluate(nodes)
                rig_names=[n.name for n in nodes];parents=[n.parent for n in nodes]
                mats=[basis@Matrix(x)@basis.inverted() for x in frames]
                create_edit_bones(rig,rig_names,mats,parents)
                precision=initialize_affine_pose(context,rig,nodes,mats,basis,expected_poses)
                precision.update(precision_retry=True,initial_error=initial_error)
                warnings.append(f"Precision rest frames used; pose error {precision['max_pose_error']:.6g}; original source pose retained")
            rig['snowdrop_rig_precision']=json.dumps(precision,allow_nan=False)
        rig['source_raw_axes']=raw_axes;rig['source_axis_convention']=axis_convention(raw_axes)
        for i,b in enumerate(bones):
            bone=arm.bones[names[i]];bone['source_index']=i;bone['source_name']=b.name;bone['source_local_matrix']=list(b.matrix);bone['source_rest_global']=[v for row in frames[i] for v in row]
            if nodes is None:bone['source_bind_global']=[v for row in exact[i] for v in row]
            bone['source_reference_global']=[v for row in reference_globals[i] for v in row]
            if compensate_scale:bone['snowdrop_presentation_global']=[v for row in default[i] for v in row]
            if i in binds:bone['source_inverse_bind']=[v for row in binds[i] for v in row]
            if i not in binds and i in auxiliary:bone['source_auxiliary_inverse']=[v for row in auxiliary[i] for v in row]
        collections={}
        for i,category in enumerate(categories):
            if category not in collections:
                collections[category]=arm.collections.new(category)
            collections[category].assign(arm.bones[names[i]])
        for category,collection in collections.items():
            collection.is_visible=category not in profile.get('hidden_categories',[])
        if nodes is None:
            rig['snowdrop_rig_mode']='Neutral bind-space rig; affine scale/shear retained as metadata, not Blender rest transforms'
        else:
            helpers=arm.collections.new('Snowdrop deform helpers')
            for i,n in enumerate(nodes):
                if i>=len(bones):
                    bone=arm.bones[n.name];helpers.assign(bone);bone['source_index']=n.source_index
            helpers.is_visible=False
            rig['snowdrop_rig_mode']='Experimental source-pose controls and per-bind deform chains'
            rig['source_scale_inheritance']='NONE' if compensate_scale else 'FULL'
            rig['source_control_count']=len(bones)
            for name in names:arm.bones[name]['source_control']=True
        for section in sections:
                path,m=section.path,section.mesh
                topology=reconstruct(m,enabled=reconstruct_topology)
                point_ids=topology.points
                triangles=blender_triangles(topology.triangles,raw_axes)
                corner_ids=[i for face in blender_triangles(topology.corners,raw_axes) for i in face]
                mesh=bpy.data.meshes.new(m.name);mesh_data.append(mesh)
                positions=[axis@Vector(m.positions[i]) for i in point_ids]
                mesh.from_pydata(positions,[],triangles)
                require(not mesh.validate(),'Blender changed reconstructed topology');mesh.update()
                require([loop.vertex_index for loop in mesh.loops]==[i for face in triangles for i in face],
                        'Blender changed source face-corner order')
                if topology.diagnostic:warnings.append(f'{m.name}: {topology.diagnostic}')
                obj=bpy.data.objects.new(m.name,mesh);objects.append(obj);col.objects.link(obj);obj.parent=rig;obj['source_path']=str(path);obj['source_paths']=json.dumps([str(p) for p in section.sources]);obj['source_mesh']=m.name;obj['source_lod']=m.metadata['lod'];obj['source_mesh_flag']=m.metadata.get('mesh_flag',0)
                if assembly_evidence is not None:
                    obj['snowdrop_section_evidence']=json.dumps(evidence_by_section[id(section)],allow_nan=False,ensure_ascii=False)
                obj['source_vertex_count']=len(m.positions)
                obj['snowdrop_reconstruct_topology']=bool(reconstruct_topology)
                obj['snowdrop_joined_boundary_edges']=topology.joined_edges
                a=mesh.attributes.new('snowdrop_source_point','INT','POINT');a.data.foreach_set('value',point_ids)
                a=mesh.attributes.new('snowdrop_source_vertex','INT','CORNER');a.data.foreach_set('value',corner_ids)
                for i,uv in enumerate(m.uv_layers):
                    corrected=blender_uv(uv)
                    layer=mesh.uv_layers.new(name=f'UV{i}')
                    layer.data.foreach_set('uv',[v for j in corner_ids for v in corrected[j]])
                if m.uv_layers:
                    mesh.uv_layers.active=mesh.uv_layers['UV0']
                    mesh.uv_layers['UV0'].active_render=True
                for poly in mesh.polygons:poly.use_smooth=True
                mesh.normals_split_custom_set([axis@Vector(m.normals[i]) for i in corner_ids])
                tangents=[blender_tangent(m.tangents[i],raw_axes) for i in corner_ids]
                a=mesh.attributes.new('snowdrop_tangent','FLOAT_VECTOR','CORNER');a.data.foreach_set('vector',[v for t in tangents for v in t[:3]])
                a=mesh.attributes.new('snowdrop_bitangent_sign','FLOAT','CORNER');a.data.foreach_set('value',[t[3] for t in tangents])
                correct_tangents=False
                if 'normal' not in section.roles and any(k in section.roles for k in ('native_normal','packed_normal','hair_direction')):
                    correct_tangents=store_source_tangent_correction(mesh,tangents,warnings)
                for channel,colors in enumerate([m.colors]+m.extra_colors):
                    if colors:
                        a=mesh.color_attributes.new(name=f'Color{channel}',type='FLOAT_COLOR',domain='POINT');a.data.foreach_set('color',[v for i in point_ids for v in colors[i]])
                if m.metadata.get('meshlets',{}).get('status')=='opaque':
                    warnings.append(f"{m.name}: {m.metadata['meshlets']['diagnostic']}")
                if m.metadata.get('color_words'):
                    obj['source_color_words']=json.dumps(m.metadata['color_words'])
                groups={}
                for vi,source_index in enumerate(point_ids):
                    row=m.weights[source_index]
                    for bi,w in row:
                        if bi not in groups:
                            group_name=names[bi] if nodes is None else nodes[mesh_maps[id(m)][bi]].name
                            groups[bi]=obj.vertex_groups.new(name=group_name)
                        groups[bi].add([vi],w,'REPLACE')
                if morphs and m.morphs:
                    # CORR_ is an observed naming convention, not a general
                    # facial graph evaluator. The MMB source Text retains all
                    # raw deltas even when keys are withheld from the UI.
                    visible={name:deltas for name,deltas in m.morphs.items()
                             if raw_correctives or native_facial or not name.casefold().startswith('corr_')}
                    omitted=[name for name in m.morphs if name not in visible]
                    if omitted:
                        obj['snowdrop_withheld_correctives']=json.dumps(omitted)
                        warnings.append(f'{m.name}: {len(omitted)} raw corrective shapes retained in source metadata; enable Include raw CORR_ shapes or native facial drivers to create keys')
                    if visible:
                        obj.shape_key_add(name='Basis',from_mix=False)
                        obj.data.shape_keys.use_relative=True
                        for name,deltas in visible.items():
                            key=obj.shape_key_add(name=name,from_mix=False);key.data.foreach_set('co',[v for p,i in zip(positions,point_ids) for v in p+axis@Vector(deltas[i])])
                            key.value=0.
                        obj.active_shape_key_index=0
                        obj['snowdrop_morph_mode']='Experimental direct half4 XYZ delta; raw corrective targets are not standalone expressions'
                if m.palette:
                    mod=obj.modifiers.new('Snowdrop skin','ARMATURE');mod.object=rig;mod.use_deform_preserve_volume=False
                else:
                    obj['snowdrop_static_geometry']=True
                mat=material_for(m,lookup,section.roles,materials,images,warnings,image_cache,pack_textures,correct_tangents=correct_tangents,eye_parallax_scale=eye_parallax_scale)
                mesh.materials.append(mat)
                image_roles=sorted({n.label for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image is not None and n.label!='POM Height.R'})
                material_kind='native' if 'native_material' in section.roles else 'preview' if section.roles else 'unassigned'
                material_status={'model':str(section.path),'mesh':m.name,'kind':material_kind,'image_roles':image_roles}
                material_summary.append(material_status)
                if material_kind=='unassigned':
                    warnings.append(f'{m.name}: no material assignment; geometry-only preview')
                elif not image_roles:
                    warnings.append(f'{m.name}: no texture images loaded; material may be constant or incomplete')
                if auto_materials and not native_graph and material_kind!='native':
                    warnings.append(f'{m.name}: no automatic native material target')

                if native_graph:
                    native=section.roles.get('native_material')
                    shapes=section.roles.get('source_facial_bindings')
                    if shapes:obj['snowdrop_source_facial_bindings']=json.dumps(shapes,allow_nan=False)
                    if not native:warnings.append(f'{m.name}: no native graph material target')
                if id(section) in alternates:
                    obj['snowdrop_alternate_geometry']=alternates[id(section)]
                    context.view_layer.update()
                    obj.hide_set(not show_alternates);obj.hide_render=not show_alternates
        col['source_auxiliary_tables']=json.dumps([{'path':str(p),'inverse_transforms':{str(i):m for i,m in auxiliary_inverse_binds(bs,aux).items()}} for p,bs,aux,_ in source_decoded])
        if native_facial:
            from .blender_facial import install_facial
            col['source_facial_driver_count']=install_facial(rig,objects)
        if native_graph:
            col['source_visuals_graph']=str(native_graph)
            txt=bpy.data.texts.new(col.name+' | BV2 source.json');texts.append(txt)
            txt.write(json_text(source_documents.snapshot()))
            txt.use_fake_user=True;col['snowdrop_source_document_text']=txt.name
        if auto_sources:
            txt=bpy.data.texts.new(col.name+' | Automatic material sources.json');texts.append(txt)
            txt.write(json_text({'schema':'snowdrop.material.discovery/1','graphs':auto_sources,'targets':auto_provenance}))
            txt.use_fake_user=True;col['snowdrop_auto_material_source_text']=txt.name
        if assembly_evidence is not None:
            col['snowdrop_section_evidence_summary']=json.dumps(summarize_sections(assembly_evidence,evidence_records),allow_nan=False,ensure_ascii=False)
        col['source_material_summary']=json.dumps(material_summary,allow_nan=False)
        if dependency_source is not None:
            from .blender_dependencies import persist
            txt=persist(dependency_source,col.name);texts.append(txt)
            col['snowdrop_dependency_source_text']=txt.name
        model_texts=[]
        for p,source in model_sources:
            txt=bpy.data.texts.new(p.name+' | MMB source.json');texts.append(txt)
            txt.write(json_text(source))
            txt.use_fake_user=True
            model_texts.append({'path':str(p),'text':txt.name,'sha256':source['sha256']})
        col['snowdrop_source_model_texts']=json.dumps(model_texts,ensure_ascii=False)
        col['snowdrop_preview_profile']=str(preview_profile) if preview_profile else 'legacy' if profile else 'none'
        col['snowdrop_reconstruct_topology']=bool(reconstruct_topology)
        col['source_rig_mode']=rig_mode
        if hierarchy_report is not None:
            col['source_animation_hierarchy']=json.dumps(hierarchy_report,allow_nan=False)
            rig['source_animation_hierarchy']=col['source_animation_hierarchy']
        if nodes is not None:col['source_scale_inheritance']=rig['source_scale_inheritance']
        col['source_axis_convention']=axis_convention(raw_axes)
        if merge_report is not None:col['source_skeleton_merge']=json.dumps(merge_report,allow_nan=False)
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
        for g in list(bpy.data.node_groups):
            if g.as_pointer() not in existing_groups and (g.get('snowdrop_generated_parallax') or g.get('snowdrop_generated_material_group')) and not g.users:
                bpy.data.node_groups.remove(g)
        for i in images:
            if not i.users:bpy.data.images.remove(i)
        for txt in texts:bpy.data.texts.remove(txt)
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
    rig_mode:EnumProperty(name='Rig mode',items=[('auto','Automatic (prefer neutral bind)','Use neutral bind if possible; otherwise use source pose. Animation support depends on the resulting rig'),('bind','Neutral bind (no imported Actions)','Require consistent neutral bind-space rig'),('affine','Source pose (animation-ready)','Source controls and per-bind deform chains; supports imported skeletal Actions'),('affine_compensated','Source pose (compensated scale)','Experimental: do not inherit parent scale on source controls; preserve scaled joint positions and full scale on deform helpers')],default='affine')
    compatible_skeletons:BoolProperty(name='Merge compatible skeletons',description='Combine compatible shared and additional bone branches; preserve per-mesh binds and reject conflicting active transforms or unrelated rigs',default=True)
    morphs:BoolProperty(name='Import morph targets (experimental)',description='Create editable shape keys, initially at zero weight',default=False)
    raw_correctives:BoolProperty(name='Include raw CORR_ shapes',description='Raw corrective deltas can distort when manually activated without their driver; source data is always retained',default=False)
    hierarchy_animation:StringProperty(name='Animation hierarchy override (ANIM)',description='Optional full-skeleton clip with alternate parent hierarchy (e.g. Rayman co-op hub); creates a separate compatible rig',subtype='FILE_PATH')
    deduplicate:BoolProperty(name='Deduplicate identical sections',default=True)
    reconstruct_topology:BoolProperty(name='Reconstruct connected topology',description='Join compatible split boundary vertices for editing; disable to retain source render vertex indices. Does not disable normal-map correction',default=True)
    show_alternates:BoolProperty(name='Show preview alternatives',default=False)
    pack_textures:BoolProperty(name='Pack textures into blend',default=False)
    raw_axes:BoolProperty(name='Keep source axes',default=False)
    textures:StringProperty(name='Texture directory',subtype='DIR_PATH')
    native_graph:StringProperty(name='Native visuals/gear graph override',subtype='FILE_PATH')
    auto_materials:BoolProperty(name='Discover native materials',description='Use exact source model and mesh targets from available visuals/gear graphs',default=True)
    eye_parallax_scale:FloatProperty(name='Eye parallax preview scale',description='Explicit environment UV multiplier; zero disables. Original engine scale unknown',default=0.,min=0.,max=1.,precision=5)
    resource_root:StringProperty(name='Extracted resource root (optional)',subtype='DIR_PATH')
    native_facial:BoolProperty(name='Native facial drivers (experimental)',default=False)
    preview_profile:StringProperty(name='Custom preview profile (optional)',subtype='FILE_PATH')
    use_legacy_preview:BoolProperty(name='Legacy preview (without native graph)',default=True)
    def execute(self,context):
        paths=[Path(self.directory)/f.name for f in self.files] or [Path(self.filepath)]
        try:col,rig,warnings=import_models(context,paths,self.lod,self.morphs,bpy.path.abspath(self.textures) if self.textures else '',self.raw_axes,self.deduplicate,self.show_alternates,self.pack_textures,self.lod_mode,self.rig_mode,bpy.path.abspath(self.native_graph) if self.native_graph else '',self.native_facial,bpy.path.abspath(self.preview_profile) if self.preview_profile else '',self.use_legacy_preview,bpy.path.abspath(self.resource_root) if self.resource_root else '',self.compatible_skeletons,reconstruct_topology=self.reconstruct_topology,auto_materials=self.auto_materials,eye_parallax_scale=self.eye_parallax_scale,hierarchy_animation=bpy.path.abspath(self.hierarchy_animation) if self.hierarchy_animation else '',raw_correctives=self.raw_correctives)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        for obj in context.selected_objects: obj.select_set(False)
        rig.select_set(True);context.view_layer.objects.active=rig
        summary=json.loads(col['source_material_summary']);loaded=sum(bool(r['image_roles']) for r in summary)
        self.report({'WARNING'} if warnings else {'INFO'},f'{col["source_rig_mode"]} rig; {loaded}/{len(summary)} textured sections; {len(warnings)} diagnostics');return {'FINISHED'}

from .blender_action import IMPORT_SCENE_OT_snowdrop_action
from .blender_animation_source import IMPORT_SCENE_OT_snowdrop_animation_source
from .blender_dependencies import IMPORT_SCENE_OT_snowdrop_graph_source
from .blender_juice import IMPORT_SCENE_OT_snowdrop_juice_source
from .blender_animation_system import IMPORT_SCENE_OT_snowdrop_animation_system_source
from .blender_mphys import IMPORT_SCENE_OT_snowdrop_physics_source
from .blender_resource_database import IMPORT_SCENE_OT_snowdrop_database_record


def menu(self,context):
    self.layout.operator('snowdrop.browser_open',text='Snowdrop Asset Browser (SDF)')
    self.layout.operator('snowdrop.browser_open',text='Browse Snowdrop Animations (SDF)').browse_animations=True
    self.layout.operator(IMPORT_SCENE_OT_snowdrop.bl_idname,text='Snowdrop Character (.mmb)')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_action.bl_idname,text='Snowdrop Animation (.anim)')
    self.layout.operator('snowdrop.action_library',text='Snowdrop Action Library')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_animation_source.bl_idname,text='Snowdrop Animation Source (.anim)')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_graph_source.bl_idname,text='Snowdrop Graph Source (BV2)')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_juice_source.bl_idname,text='Snowdrop Juice Source (.juice)')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_animation_system_source.bl_idname,text='Snowdrop Animation System Source')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_physics_source.bl_idname,text='Snowdrop Physics Source (.mphys)')
    self.layout.operator(IMPORT_SCENE_OT_snowdrop_database_record.bl_idname,text='Snowdrop Database Record (.sqlite3)')

def register():
    from . import blender_browser, blender_action_library, blender_section_visibility
    blender_browser.register()
    blender_action_library.register()
    blender_section_visibility.register()
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_action)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_animation_source)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_graph_source)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_juice_source)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_animation_system_source)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_physics_source)
    bpy.utils.register_class(IMPORT_SCENE_OT_snowdrop_database_record)
    bpy.types.TOPBAR_MT_file_import.append(menu)

def unregister():
    from . import blender_browser, blender_action_library, blender_section_visibility
    bpy.types.TOPBAR_MT_file_import.remove(menu)
    blender_section_visibility.unregister()
    blender_action_library.unregister()
    blender_browser.unregister()
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_database_record)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_physics_source)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_animation_system_source)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_juice_source)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_graph_source)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_animation_source)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop_action)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_snowdrop)
