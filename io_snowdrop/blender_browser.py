"""Native Blender import dialog. All Blender API calls stay on the main thread."""
import json
from pathlib import Path, PurePosixPath
import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty,
                       FloatProperty, IntProperty, PointerProperty, StringProperty)
from bpy_extras.io_utils import ImportHelper

from .browser_session import BrowserSession, MODEL_EXTS
from .sdf_browser_core import suffix, archive_name
from .snowdrop_extract import safe_output

_session = None
_rows = []
_plan = None
_updating = False
_generation = 0
_pending = set()


def invalidate_plan():
    global _plan, _generation
    _plan = None
    _generation += 1


def state(context):
    return context.window_manager.snowdrop_browser


def selected(s):
    return _rows[s.index] if 0 <= s.index < len(_rows) else None


def open_dialog(context, name):
    # Finish the current file-selector/confirmation operator before opening
    # another dialog. The child owns its own modal handler.
    window = context.window
    session = _session
    generation = _generation
    def invoke():
        _pending.discard(invoke)
        if _session is None or _session is not session or generation != _generation or window is None:
            return None
        try:
            if any(w == window for w in bpy.context.window_manager.windows):
                with bpy.context.temp_override(window=window):
                    getattr(bpy.ops.snowdrop,name)('INVOKE_DEFAULT')
        except (ReferenceError,RuntimeError) as exc:
            print('Snowdrop browser dialog could not open:',exc)
        return None
    _pending.add(invoke)
    bpy.app.timers.register(invoke,first_interval=0.0)
    return {'FINISHED'}


from .blender_action import active_rig, animation_target_error


def character_hint(rig):
    from .animation_reference import character_family
    from .blender_action import rig_source_paths
    return character_family(rig_source_paths(rig)).replace('_',' ') if rig is not None else ''


def automatic_animation_reference(rig):
    if _session is None:return None
    path=_session.suggest_animation_reference(character_hint(rig))
    return _session.animation_reference(path) if path else None


def animation_details(path, context):
    rig=active_rig(context)
    bones=None
    lines=[]
    if rig is not None and 'source_control_count' in rig:
        try:
            from .blender_action import rig_controls
            _,bones,_,_=rig_controls(rig)
        except (ValueError,RuntimeError) as exc:
            lines.append('Target: '+str(exc))
    info=_session.animation_info(path,bones)
    lines.append(f"{info['frames']} samples · {info['rate']:g} Hz · {info['duration']:.3f} s")
    lines.append(f"{info['bones']} source bones")
    if bones is not None:
        if info['compatible']:
            lines.append('Compatible: identity-only root wrappers omitted' if info.get('identity_wrappers') else 'Direct skeleton binding')
        elif info['parent_conflicts']:
            lines.append(f"Incompatible: {len(info['parent_conflicts'])} parent conflicts")
        else:
            lines.append(f"{len(info['extra_source'])} extra source bones; reference-checked binding required")
            hint=_session.suggest_animation_reference(character_hint(rig))
            lines.append('Automatic reference candidate found; verified during import.' if hint else 'Reference override may be needed.')
        if info['missing_target']:
            lines.append(f"{len(info['missing_target'])} target bones use defaults")
    elif animation_target_error(rig):
        lines.append(animation_target_error(rig))
    return lines


def selection_changed(s, context):
    if _updating or _session is None:
        return
    row = selected(s)
    s.variant = ''
    s.shop = False
    s.details = ''
    if row is None:
        return
    try:
        detail = _session.detail(row)
        lines = [detail.get('status', row.get('status', ''))]
        if detail.get('all_parts'):
            lines.append('Archives: '+', '.join(archive_name(p) for p in detail['all_parts']))
        if detail.get('missing_parts'):
            lines.append('Missing: '+', '.join(archive_name(p) for p in detail['missing_parts']))
        if row.get('name_source'):
            lines.append('Name source: '+PurePosixPath(row['name_source']).name)
        if row.get('main_gears'):
            lines.append('Main gear: '+', '.join(PurePosixPath(p).stem for p in row['main_gears']))
        if row.get('shop_gears'):
            lines.append('Shop gear: '+', '.join(PurePosixPath(p).stem for p in row['shop_gears']))
        if row.get('diagnostic') or detail.get('diagnostic'):
            lines.append(row.get('diagnostic') or detail['diagnostic'])
        if row['kind']=='resource' and suffix(row['path'])=='.anim' and detail.get('status')=='ready':
            if row.get('reason'):
                from .animation_catalog import STATUS_LABELS
                lines.append(STATUS_LABELS[row['status']]+': '+row['reason'])
                if 'frames' in row:lines.append(f"{row['frames']} samples · {row['rate']:g} Hz · {row['duration']:.3f} s")
            else:
                try:lines.extend(animation_details(row['path'],context))
                except Exception as exc:lines.append('Clip preview: '+str(exc))
        s.details = '\n'.join(x for x in lines if x)
    except Exception as exc:
        s.details = str(exc)


def refresh(s, context):
    global _rows, _updating
    if _updating or _session is None:
        return
    _updating = True
    old = selected(s)
    old_variant, old_shop = s.variant, s.shop
    try:
        extension=s.animation_format if s.view=='animations' else s.extension.strip().lower()
        analyzed=None
        s.scan_status=''
        if s.view=='animations' and extension=='.anim' and not animation_target_error(active_rig(context)):
            try:
                from .blender_action import rig_controls
                _,bones,_,_=rig_controls(active_rig(context))
                analyzed=_session.analyzed_animations(s.query,bones,s.compatibility,s.page)
            except (ValueError,RuntimeError):
                pass
        if analyzed is None:
            _rows, more = _session.browse(s.view, s.query, extension, s.folder, s.page)
        else:
            _rows,more,result=analyzed
            from .animation_catalog import READY
            s.scan_status=f"{sum(r['status'] in READY for r in result['rows'])}/{len(result['rows'])} compatible candidates"+(' · scan limited' if result['truncated'] else '')
            if result['reference_diagnostic']:s.scan_status+=' · reference unavailable'
        s.items.clear()
        for row in _rows:
            item = s.items.add()
            item.label = row['name']
            item.path = row['path']
            item.kind = row['kind']
            if row.get('status') and row.get('reason'):
                from .animation_catalog import STATUS_LABELS
                item.status=STATUS_LABELS[row['status']]
        s.index = next((i for i,r in enumerate(_rows) if old and r['path']==old['path']), 0 if _rows else -1)
        s.status = f'Page {s.page+1} · {len(_rows)} entries'+(' · more available' if more else '')
        s.has_next = more
    except Exception as exc:
        _rows = []
        s.items.clear()
        s.index = -1
        s.status = str(exc)
        s.has_next = False
    finally:
        _updating = False
    selection_changed(s, context)
    current = selected(s)
    if old and current and old['path'] == current['path'] and old['kind'] == current['kind']:
        s.variant, s.shop = old_variant, old_shop


def filter_changed(s, context):
    global _updating
    if _updating:
        return
    _updating = True
    try:
        s.page = 0
    finally:
        _updating = False
    refresh(s, context)


class SNOWDROP_PG_browser_item(bpy.types.PropertyGroup):
    label: StringProperty()
    path: StringProperty()
    kind: StringProperty()
    checked: BoolProperty()
    available: BoolProperty()
    status: StringProperty()


class SNOWDROP_PG_browser_state(bpy.types.PropertyGroup):
    view: EnumProperty(name='View', items=[
        ('costumes','Costumes','Localized costume definitions'),
        ('characters','Model groups','Path-derived model families'),
        ('maps','Maps','Authored map-folder labels'),
        ('animations','Animations','Clips and animation-system source resources'),
        ('folders','Folders','Native directory hierarchy'),
        ('resources','All resources','Every indexed resource, including unsupported types')], update=filter_changed)
    query: StringProperty(name='Search', update=filter_changed)
    animation_format: EnumProperty(name='Format',items=[
        ('.anim','Clips (.anim)','Baked skeletal animations'),
        ('.manimsys','Animation systems','Inspect original animation-system graph'),
        ('.manimsubsys','Animation subsystems','Inspect original subsystem graph'),
        ('.serveranim','Server animations','Inspect original server animation source')],update=filter_changed)
    compatibility: EnumProperty(name='Compatibility',items=[('all','All analyzed','All matching clips'),('ready','Compatible','Direct and reference-compatible candidates'),('issues','Needs attention','Unavailable, unsupported or incompatible clips')],default='all',update=filter_changed)
    scan_status: StringProperty()
    extension: StringProperty(name='Extension', description='Exact suffix, e.g. .mmb; blank for all', update=filter_changed)
    folder: StringProperty(name='Folder', update=filter_changed)
    page: IntProperty(default=0, min=0, update=refresh)
    has_next: BoolProperty()
    items: CollectionProperty(type=SNOWDROP_PG_browser_item)
    index: IntProperty(default=-1, min=-1, update=selection_changed)
    details: StringProperty()
    status: StringProperty()
    variant: StringProperty(name='Model path', description='Optional exact model path from the selected group')
    shop: BoolProperty(name='Costume-shop gear', default=False)
    related: BoolProperty(name='Related files (raw models)', description='Costume gear references are always followed', default=True)
    animations: BoolProperty(name='Include animations', default=False)
    cache: StringProperty(name='Cache directory', subtype='DIR_PATH')
    planned: CollectionProperty(type=SNOWDROP_PG_browser_item)
    assemblies: CollectionProperty(type=SNOWDROP_PG_browser_item)
    assembly_index: IntProperty(default=0,min=0)
    applied_assembly: IntProperty(default=-1,min=-1)
    plan_index: IntProperty(default=0, min=0)


class SNOWDROP_UL_browser(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index=0, flt_flag=0):
        row = layout.row(align=True)
        row.label(text=item.label, icon='FILE_FOLDER' if item.kind=='folder' else 'FILE')
        if item.kind=='resource':
            row.label(text=item.status or item.path)


class SNOWDROP_UL_plan(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index=0, flt_flag=0):
        row=layout.row(align=True)
        check=row.row(align=True);check.enabled=item.available
        check.prop(item,'checked',text='')
        row.label(text=item.label)
        row.label(text=item.status)


class SNOWDROP_OT_browser_copy_path(bpy.types.Operator):
    bl_idname='snowdrop.browser_copy_path'
    bl_label='Copy native resource path'
    path: StringProperty()
    def execute(self, context):
        context.window_manager.clipboard=self.path
        return {'FINISHED'}


class SNOWDROP_OT_browser_page(bpy.types.Operator):
    bl_idname='snowdrop.browser_page'
    bl_label='Browse page'
    delta: IntProperty(default=1)
    def execute(self, context):
        s=state(context)
        if self.delta<0 and s.page>0 or self.delta>0 and s.has_next:
            s.page=max(0,s.page+self.delta)
        return {'FINISHED'}


class SNOWDROP_OT_browser_up(bpy.types.Operator):
    bl_idname='snowdrop.browser_up'
    bl_label='Parent folder'
    def execute(self, context):
        s=state(context)
        parent=str(PurePosixPath(s.folder).parent)
        s.folder='' if parent=='.' else parent
        return {'FINISHED'}


class SNOWDROP_OT_browser_open(bpy.types.Operator, ImportHelper):
    bl_idname='snowdrop.browser_open'
    bl_label='Open Snowdrop Archive'
    filename_ext='.sdftoc'
    filter_glob: StringProperty(default='*.sdftoc',options={'HIDDEN'})
    archives: StringProperty(name='Archive directory (optional)',subtype='DIR_PATH')
    change_archive: BoolProperty(default=False,options={'HIDDEN'})
    browse_animations: BoolProperty(default=False,options={'HIDDEN'})

    def invoke(self, context, event):
        if _session is not None and not self.change_archive:
            if self.browse_animations:
                s=state(context);s.view='animations';s.animation_format='.anim'
                s.query=character_hint(active_rig(context));s.page=0
            return open_dialog(context,'browser_dialog')
        return ImportHelper.invoke(self,context,event)

    def execute(self, context):
        global _session, _rows, _updating
        wm=context.window_manager
        wm.progress_begin(0,1)
        try:
            new=BrowserSession(bpy.path.abspath(self.filepath),
                bpy.path.abspath(self.archives) if self.archives else None)
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        finally:
            wm.progress_end()
        if _session is not None:
            _session.close()
        _session=new
        invalidate_plan()
        _rows=[]
        s=state(context)
        _updating=True
        try:
            s.items.clear();s.planned.clear()
            s.index=-1;s.plan_index=0;s.details='';s.variant='';s.shop=False
            s.folder='';s.extension='';s.page=0
            s.view='animations' if self.browse_animations else 'costumes'
            s.animation_format='.anim';s.query=character_hint(active_rig(context)) if self.browse_animations else ''
        finally:
            _updating=False
        if not s.cache:
            s.cache=bpy.utils.user_resource('DATAFILES',path='snowdrop/cache',create=True)
        return open_dialog(context,'browser_dialog')


class SNOWDROP_OT_scan_animations(bpy.types.Operator):
    bl_idname='snowdrop.scan_animations'
    bl_label='Analyze matching clips'
    bl_description='Check matching animation headers, codecs and target binding; bounded scan, not a full Action bake'
    def execute(self,context):
        s=state(context);rig=active_rig(context)
        if _session is None or s.view!='animations' or s.animation_format!='.anim':
            self.report({'ERROR'},'Open the animation clip browser');return {'CANCELLED'}
        error=animation_target_error(rig)
        if error:self.report({'ERROR'},error);return {'CANCELLED'}
        from .blender_action import rig_controls
        wm=context.window_manager
        wm.progress_begin(0,1)
        try:
            _,bones,_,_=rig_controls(rig)
            result=_session.scan_animations(s.query,bones,character_hint(rig),
                progress=lambda i,n:wm.progress_update(i/max(1,n)))
            s.page=0
            refresh(s,context)
        except Exception as exc:self.report({'ERROR'},str(exc));return {'CANCELLED'}
        finally:wm.progress_end()
        self.report({'INFO'},f"Analyzed {len(result['rows'])} clips")
        return {'FINISHED'}


class SNOWDROP_OT_browser_dialog(bpy.types.Operator):
    bl_idname='snowdrop.browser_dialog'
    bl_label='Snowdrop Asset Browser'

    def invoke(self, context, event):
        if _session is None:
            return {'CANCELLED'}
        invalidate_plan()
        self._session = _session
        self._generation = _generation
        refresh(state(context),context)
        return context.window_manager.invoke_props_dialog(self,width=1000,confirm_text='Open / Review')

    def draw(self, context):
        s=state(context);layout=self.layout
        if _session is None or getattr(self,'_session',None) is not _session or getattr(self,'_generation',None)!=_generation:
            layout.label(text='Browser changed; close and reopen this dialog.');return
        row=layout.row()
        row.label(text=str(_session.catalog.toc),icon='FILE_FOLDER')
        row.operator_context='INVOKE_DEFAULT'
        op=row.operator('snowdrop.browser_open',text='Change archive')
        op.change_archive=True;op.browse_animations=s.view=='animations'
        layout.prop(s,'view',expand=True)
        row=layout.row(align=True);row.prop(s,'query')
        if s.view in ('resources','folders'):row.prop(s,'extension')
        if s.view=='animations':
            row.prop(s,'animation_format')
            rig=active_rig(context)
            layout.label(text='Animation target: '+(rig.name if rig is not None else 'None selected'))
            error=animation_target_error(rig)
            if error:layout.label(text=error,icon='INFO')
            if s.animation_format=='.anim' and not error:
                layout.operator('snowdrop.action_library',text='Previously imported Actions',icon='ACTION')
                row=layout.row();row.operator('snowdrop.scan_animations')
                if s.scan_status:row.prop(s,'compatibility')
                layout.label(text=s.scan_status or 'Analyze matching clips to filter by rig and codec compatibility.')
        if s.view=='folders':
            row=layout.row(align=True);row.operator('snowdrop.browser_up',text='',icon='TRIA_UP');row.prop(s,'folder')
        columns=layout.split(factor=0.62)
        left=columns.column()
        left.template_list('SNOWDROP_UL_browser','resources',s,'items',s,'index',rows=12)
        row=left.row(align=True)
        prev=row.row();prev.enabled=s.page>0;prev.operator('snowdrop.browser_page',text='Previous').delta=-1
        row.label(text=s.status)
        nxt=row.row();nxt.enabled=s.has_next;nxt.operator('snowdrop.browser_page',text='Next').delta=1
        right=columns.column()
        row_data=selected(s)
        if row_data is not None:
            right.label(text=row_data['name'])
            right.label(text='Native path:')
            right.label(text=row_data['path'])
            right.operator('snowdrop.browser_copy_path',text='Copy native path',icon='COPYDOWN').path=row_data['path']
            for line in s.details.splitlines():
                right.label(text=line)
            if row_data['kind']=='costume':
                right.prop(s,'shop')
            if row_data['kind']=='character':
                right.prop(s,'variant')
                right.label(text=f"{len(row_data['paths'])} model resources")
                right.label(text='Choose source assembly or individual models in Review.')
            if row_data['kind']=='folder':
                right.label(text='Open to browse this folder.')
        layout.prop(s,'cache')
        row=layout.row();row.prop(s,'related');row.prop(s,'animations')
        layout.label(text='Review files before extraction or import. No thumbnails or background indexing in this version.')

    def execute(self, context):
        global _plan
        s=state(context);row=selected(s)
        if _session is None or getattr(self,'_session',None) is not _session or getattr(self,'_generation',None)!=_generation:
            self.report({'ERROR'},'Browser changed; reopen it');return {'CANCELLED'}
        if row is None:
            self.report({'ERROR'},'Select an indexed resource');return {'CANCELLED'}
        if row['kind']=='folder':
            s.folder=row['path'];s.view='folders';s.query='';s.extension='';s.page=0
            return open_dialog(context,'browser_dialog')
        invalidate_plan()
        try:
            _plan=_session.review(row,shop=s.shop,related=s.related,animations=s.animations,variant=s.variant)
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        s.planned.clear()
        defaults=set(_plan['default_checked'])
        for r in sorted(_plan['rows'],key=lambda r:(suffix(r['path']) not in MODEL_EXTS,r['path'])):
            item=s.planned.add()
            item.path=r['path'];item.label=PurePosixPath(r['path']).name
            item.available=r['status']=='ready';item.status=r['status']
            item.checked=item.path in defaults
        s.plan_index=0
        s.assemblies.clear()
        for choice in _plan.get('assembly_candidates',[]):
            item=s.assemblies.add();item.label=choice['label'];item.path=str(choice['id'])
            item.available=bool(choice['core_models']) and not choice['missing_models']
            item.status=f"{len(choice['core_models'])} models"+(f" + {len(choice['optional_models'])} optional" if choice['optional_models'] else '')+(' · review' if choice['review_required'] else '')+(' · incomplete' if not item.available else '')
        s.applied_assembly=_plan.get('default_assembly',-1)
        s.assembly_index=max(0,s.applied_assembly)
        return open_dialog(context,'browser_review')


class SNOWDROP_UL_assemblies(bpy.types.UIList):
    def draw_item(self,context,layout,data,item,icon,active_data,active_propname,index=0,flt_flag=0):
        row=layout.row(align=True)
        row.label(text=item.label,icon='OUTLINER_OB_ARMATURE')
        row.label(text=item.status)


class SNOWDROP_OT_apply_assembly(bpy.types.Operator):
    bl_idname='snowdrop.apply_assembly'
    bl_label='Select referenced models'
    bl_description='Replace checked files with this source assembly and its dependency candidates. Review visibility alternatives before import'
    generation: IntProperty(default=-1,options={'HIDDEN'})
    def execute(self,context):
        s=state(context)
        if _plan is None or self.generation!=_generation or not 0<=s.assembly_index<len(_plan.get('assembly_candidates',[])):
            self.report({'ERROR'},'Choose a current source assembly');return {'CANCELLED'}
        from .character_assembly import checked_for_choice
        choice=_plan['assembly_candidates'][s.assembly_index]
        try:checked=set(checked_for_choice(_plan,choice))
        except ValueError as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}
        for item in s.planned:item.checked=item.path in checked
        s.applied_assembly=choice['id']
        self.report({'INFO'},'Selected '+str(len(choice['core_models']))+' referenced models; review visibility and alternatives')
        return {'FINISHED'}


class SNOWDROP_OT_browser_review(bpy.types.Operator):
    bl_idname='snowdrop.browser_review'
    bl_label='Review Snowdrop resources'
    bl_options={'UNDO'}
    action: EnumProperty(name='Action',items=[
        ('import','Import MMB','Extract checked files and import checked MMBs'),
        ('animation','Import animation','Extract the active ANIM clip and bake a Blender Action'),
        ('extract','Extract','Extract checked files only'),
        ('inspect','Inspect active resource','Store the active row and inspect its decoded source in a Blender Text')])
    textures: StringProperty(name='Texture directory override',subtype='DIR_PATH')
    native_graph: StringProperty(name='Native visuals/gear graph override',subtype='FILE_PATH')
    auto_materials: BoolProperty(name='Discover native materials',default=True)
    eye_parallax_scale: FloatProperty(name='Eye parallax preview scale',description='Explicit environment UV multiplier; zero disables. Original engine scale unknown',default=0.,min=0.,max=1.,precision=5)
    pack_textures: BoolProperty(name='Pack textures',default=False)
    reconstruct_topology: BoolProperty(name='Reconstruct connected topology',description='Join compatible split boundary vertices for editing; disable to retain source render vertex indices. Does not disable normal-map correction',default=True)
    rig_mode: EnumProperty(name='Rig mode',items=[('auto','Automatic (prefer neutral bind)','Use neutral bind if possible; otherwise use source pose. Animation support depends on the resulting rig'),('bind','Neutral bind (no imported Actions)','Require consistent neutral bind-space rig'),('affine','Source pose (animation-ready)','Source controls and per-bind deform chains; supports imported skeletal Actions'),('affine_compensated','Source pose (compensated scale)','Experimental: do not inherit parent scale on source controls; preserve scaled joint positions and full scale on deform helpers')],default='affine')
    morphs: BoolProperty(name='Import morph targets (experimental)',description='Create editable shape keys, initially at zero weight',default=False)
    raw_correctives: BoolProperty(name='Include raw CORR_ shapes',description='Raw corrective deltas can distort without drivers; source data is retained',default=False)
    hierarchy_animation: StringProperty(name='Animation hierarchy override (ANIM)',description='Optional extracted full-skeleton clip for alternate parent hierarchy',subtype='FILE_PATH')
    target_name: StringProperty(name='Target armature')
    start: FloatProperty(name='Start frame',default=1.)
    activate: BoolProperty(name='Activate Action',default=True)
    fit_range: BoolProperty(name='Fit scene range to Action',description='Set playback range and move playhead to imported start when activating',default=False)
    reference_path: StringProperty(name='Reference override (native MMB path)',description='Only used if direct binding fails; blank resolves the base model automatically')

    def invoke(self, context, event):
        if _plan is None:return {'CANCELLED'}
        self._generation=_generation
        self._session=_session
        self.action=_plan.get('default_action','extract')
        rig=active_rig(context)
        self.target_name=rig.name if rig is not None else ''
        self.reference_path=''
        return context.window_manager.invoke_props_dialog(self,width=900,confirm_text='Execute')

    def draw(self,context):
        s=state(context);layout=self.layout
        if _plan is None or getattr(self,'_generation',None)!=_generation or getattr(self,'_session',None) is not _session:
            layout.label(text='Review expired; reopen the browser.');return
        layout.prop(self,'action',expand=True)
        choices=_plan.get('assembly_candidates',[])
        if choices and self.action=='import':
            layout.label(text='Source assembly choices (visibility not evaluated)')
            layout.template_list('SNOWDROP_UL_assemblies','assemblies',s,'assemblies',s,'assembly_index',rows=min(4,len(choices)))
            if 0<=s.assembly_index<len(choices):
                choice=choices[s.assembly_index]
                row=layout.row();row.enabled=bool(choice['core_models']) and not choice['missing_models'];row.operator('snowdrop.apply_assembly').generation=_generation
                if s.applied_assembly==choice['id']:layout.label(text='Applied; individual checkboxes may override model membership.')
                layout.label(text=f"{len(choice['dependencies'])} referenced resources · {len(choice['missing_dependencies'])} unavailable dependencies")
                if choice['optional_models']:layout.label(text='Runtime-controlled props left unchecked; enable individually if wanted.',icon='INFO')
                if choice['review_required']:layout.label(text='May contain mutually exclusive models; review checked models before importing.',icon='INFO')
                from .section_visibility import visibility_candidate
                candidates=sum(visibility_candidate(t) for t in choice['targets'])
                if candidates:layout.label(text=f'{candidates} mesh targets with visibility fields or candidate input links; runtime state unresolved.')
                if choice['missing_models']:layout.label(text='Incomplete assembly: required models unavailable.',icon='ERROR')
        layout.template_list('SNOWDROP_UL_plan','plan',s,'planned',s,'plan_index',rows=13)
        if 0<=s.plan_index<len(s.planned):
            active=s.planned[s.plan_index].path
            layout.label(text=active)
            layout.operator('snowdrop.browser_copy_path',text='Copy active path',icon='COPYDOWN').path=active
        layout.label(text=f'{sum(r.checked and r.available for r in s.planned)} checked / {len(s.planned)} planned')
        if self.action=='inspect':
            layout.label(text='Inspect uses the active row, not all checked files.')
        if self.action=='animation':
            layout.label(text='Import uses the active .anim row, not all checked files.')
            layout.prop_search(self,'target_name',context.scene,'objects')
            layout.prop(self,'start');layout.prop(self,'activate')
            if self.activate:layout.prop(self,'fit_range')
            layout.label(text='Direct or reference-checked costume binding is automatic.')
            layout.prop(self,'reference_path')
            target=context.view_layer.objects.get(self.target_name)
            if target is not None and target.type=='ARMATURE' and not self.reference_path:
                hint=_session.suggest_animation_reference(character_hint(target))
                if hint:layout.label(text='Base reference candidate: '+PurePosixPath(hint).name)
            error=animation_target_error(target)
            if error:layout.label(text=error,icon='ERROR')
        if self.action=='import':
            layout.label(text='Only checked MMB files are imported. Keep unrelated variants separate.')
            layout.prop(self,'rig_mode');layout.prop(self,'reconstruct_topology');layout.prop(self,'morphs')
            if self.morphs:layout.prop(self,'raw_correctives')
            layout.prop(self,'hierarchy_animation')
            layout.prop(self,'textures');layout.prop(self,'auto_materials');layout.prop(self,'eye_parallax_scale');layout.prop(self,'native_graph');layout.prop(self,'pack_textures')
        missing=[r for r in _plan['rows'] if r['path'] in _plan['preferred_models'] and r['status']!='ready']
        if missing:layout.label(text=f'{len(missing)} suggested models unavailable; no partial family preselected.',icon='ERROR')
        for diagnostic in _plan['diagnostics'][:3]:
            layout.label(text=diagnostic)
        layout.label(text='Files are cached under the TOC fingerprint. Existing conflicts are never overwritten.')

    def execute(self,context):
        s=state(context)
        try:
            if _session is None or _plan is None or getattr(self,'_generation',None)!=_generation or getattr(self,'_session',None) is not _session:
                raise ValueError('Review expired; reopen the browser')
            if not s.cache:raise ValueError('Choose a writable cache directory')
            valid={r['path'] for r in _plan['rows'] if r['status']=='ready'}
            if self.action in ('inspect','animation'):
                if not 0<=s.plan_index<len(s.planned):raise ValueError('Select a resource')
                chosen=[s.planned[s.plan_index].path]
            else:
                chosen=[r.path for r in s.planned if r.checked and r.available]
            if not chosen or any(p not in valid for p in chosen):raise ValueError('Select available resources')
            chosen=list(dict.fromkeys(chosen))
            models=[p for p in chosen if suffix(p)=='.mmb']
            if self.action=='import' and (not models or any(suffix(p)=='.bvm' for p in chosen)):
                raise ValueError('Choose supported MMB models; legacy BVM conversion is not implemented')
            if self.action=='animation':
                from .blender_action import rig_controls, import_action
                if len(chosen)!=1 or suffix(chosen[0])!='.anim':
                    raise ValueError('Select one ANIM clip in the review list')
                target=context.view_layer.objects.get(self.target_name)
                rig_controls(target)
                def resolve_reference():
                    if self.reference_path:
                        return _session.animation_reference(self.reference_path)
                    return automatic_animation_reference(target)
            cache=Path(bpy.path.abspath(s.cache))
            manifest,report=_session.extract(_plan,chosen,cache,database=self.action=='inspect')
            root=report.parent
            successes={r['path']:r for r in manifest['files'] if r['result'] in ('extracted','already present')}
            failed=[p for p in chosen if p not in successes]
            if failed:
                errors=[r.get('error',r['result']) for r in manifest['files'] if r['path'] in failed]
                raise ValueError(f'{len(failed)} selected resources failed; see {report}: {errors[0] if errors else failed[0]}')
            if self.action=='inspect':
                from .blender_resource_database import import_database_record
                if 'resource_database' not in manifest:raise ValueError(manifest.get('database_error','No source database produced'))
                row=successes[chosen[0]]
                kind='dds_top' if suffix(row['path'])=='.dds' else 'source'
                if row.get('database',{}).get('status') in ('database_error','decoder_error'):
                    raise ValueError(row['database'].get('diagnostic','Source decoding failed; extracted bytes retained'))
                txt=import_database_record(root/manifest['resource_database'],chosen[0],kind)
                self.report({'INFO'},'Source record: '+txt.name)
            elif self.action=='animation':
                path=safe_output(root,successes[chosen[0]]['output'])
                action=import_action(context,target,path,start=self.start,activate=self.activate,reference_resolver=resolve_reference,fit_range=self.fit_range)
                action['source_resource_path']=chosen[0]
                self.report({'INFO'},f'Imported {action.name}: {action["source_samples"]} samples; {action["source_missing_controls"]} controls at defaults')
            elif self.action=='import':
                from .blender import import_models
                paths=[safe_output(root,successes[p]['output']) for p in models]
                textures=bpy.path.abspath(self.textures) if self.textures else ''
                from .character_assembly import material_graph_scope
                graph_keys=material_graph_scope(_plan,chosen,s.applied_assembly)
                graphs=[safe_output(root,successes[p]['output']) for p in graph_keys]
                from .section_visibility import build_section_index
                # Do not attribute archive selectors to an explicit graph override.
                evidence=build_section_index(_plan,graph_keys,dict(zip(models,paths))) if not self.native_graph else None
                col,rig,warnings=import_models(context,paths,textures=textures,
                    rig_mode=self.rig_mode,morphs=self.morphs,compatible_skeletons=True,resource_root=str(root),
                    native_graph=bpy.path.abspath(self.native_graph) if self.native_graph else '',
                    pack_textures=self.pack_textures,use_legacy_preview=True,
                    reconstruct_topology=self.reconstruct_topology,auto_materials=self.auto_materials,material_graphs=graphs,eye_parallax_scale=self.eye_parallax_scale,hierarchy_animation=bpy.path.abspath(self.hierarchy_animation) if self.hierarchy_animation else '',raw_correctives=self.raw_correctives,assembly_evidence=evidence)
                selected_graphs=[p for p in chosen if suffix(p) in ('.mcompoundnode','.mgraphobject')]
                col['snowdrop_assembly_review']=json.dumps({'schema':'snowdrop.assembly_review/1','models':models,'graphs':selected_graphs,'material_graphs':graph_keys,'applied_choice':s.applied_assembly,'matching_choices':[{'label':c['label'],'graphs':c['graphs'],'visibility':c['visibility']} for c in _plan.get('assembly_candidates',[]) if set(c['core_models']).issubset(models) and set(models).issubset(c['models']) and set(c['graphs']).issubset(selected_graphs)]},allow_nan=False)
                for obj in context.selected_objects:obj.select_set(False)
                if rig is not None:
                    rig.select_set(True);context.view_layer.objects.active=rig
                summary=json.loads(col['source_material_summary']);loaded=sum(bool(r['image_roles']) for r in summary)
                self.report({'WARNING'} if warnings else {'INFO'},f'Imported {col.name}; {loaded}/{len(summary)} textured sections; {len(warnings)} diagnostics')
            else:
                self.report({'INFO'},f'{len(successes)} files ready in {root}')
            invalidate_plan()
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc));return {'CANCELLED'}


CLASSES=(SNOWDROP_PG_browser_item,SNOWDROP_PG_browser_state,SNOWDROP_UL_browser,SNOWDROP_UL_plan,SNOWDROP_UL_assemblies,SNOWDROP_OT_apply_assembly,
         SNOWDROP_OT_browser_copy_path,SNOWDROP_OT_browser_page,SNOWDROP_OT_browser_up,SNOWDROP_OT_browser_open,
         SNOWDROP_OT_scan_animations,SNOWDROP_OT_browser_dialog,SNOWDROP_OT_browser_review)


def register():
    for cls in CLASSES:bpy.utils.register_class(cls)
    bpy.types.WindowManager.snowdrop_browser=PointerProperty(type=SNOWDROP_PG_browser_state,options={'SKIP_SAVE'})


def unregister():
    global _session, _rows
    invalidate_plan()
    for callback in tuple(_pending):
        if bpy.app.timers.is_registered(callback):bpy.app.timers.unregister(callback)
    _pending.clear()
    if _session is not None:_session.close()
    _session=None;_rows=[]
    del bpy.types.WindowManager.snowdrop_browser
    for cls in reversed(CLASSES):bpy.utils.unregister_class(cls)
