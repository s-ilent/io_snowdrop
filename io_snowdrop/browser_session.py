"""Shared session for a native browser; no bpy, Qt, or game-specific label table."""
from pathlib import Path, PurePosixPath
import hashlib

from .sdf_browser_core import Catalog, suffix
from .sdf_asset_browser import matches, preferred_models, character_root, words


PAGE_SIZE = 100
MODEL_EXTS = {'.mmb', '.bvm'}
ANIMATION_BROWSE_EXTS = {'.anim', '.serveranim', '.manimsys', '.manimsubsys'}


class BrowserSession:
    def __init__(self, toc, root=None, **kwargs):
        self.catalog = Catalog(toc, root, **kwargs)
        self._costumes = None
        self._animation_scan = None
        try:
            self.fingerprint = hashlib.sha256(self.catalog.toc.read_bytes()).hexdigest()
        except OSError:
            self.catalog.close()
            raise

    def close(self):
        self.catalog.close()

    def browse(self, view, text='', extension='', folder='', page=0):
        offset = max(0, page) * PAGE_SIZE
        c = self.catalog
        if view == 'costumes':
            if self._costumes is None:
                self._costumes = c.costumes(limit=10000)[0]
            rows = [dict(r, kind='costume') for r in self._costumes
                    if matches(' '.join([r['name'], r['path'], *r.get('main_gears', []), *r.get('shop_gears', [])]), text)]
            return rows[offset:offset+PAGE_SIZE], offset+PAGE_SIZE < len(rows)
        if view == 'characters':
            rows, total = c.characters(text, offset, PAGE_SIZE)
            return [dict(r, kind='character', path=r['root']) for r in rows], offset+PAGE_SIZE < total
        if view == 'maps':
            rows, total = c.map_names(text, offset, PAGE_SIZE)
            return [dict(r, kind='folder', path=r['root']) for r in rows], offset+PAGE_SIZE < total
        if view == 'folders':
            return self.folders(folder, text, extension, offset)
        if view == 'animations':
            if extension and extension not in ANIMATION_BROWSE_EXTS:
                raise ValueError('Unsupported animation browse filter')
            extension = extension or '.anim'
        entries, more = c.search(text, extension, PAGE_SIZE, offset=offset)
        return [self.resource_row(e.path) for e in entries], more

    def scan_animations(self,query,bones,family='',*,progress=lambda *a:None):
        """Explicit rescan; never scan the whole archive during search edits."""
        from .animation_catalog import scan,target_key
        from .mmb24 import headers
        reference=None;diagnostic=''
        path=self.suggest_animation_reference(family)
        if path:
            try:reference=headers(self.animation_reference(path)[1])[0]
            except (ValueError,OSError) as exc:diagnostic=str(exc)
        result=scan(self.catalog,query,bones,reference,progress=progress)
        result['reference_path']=path
        result['reference_diagnostic']=diagnostic
        self._animation_scan=(query,target_key(bones),result)
        return result

    def analyzed_animations(self,query,bones,mode='all',page=0):
        from .animation_catalog import target_key,filtered
        cached=self._animation_scan
        if cached is None or cached[:2]!=(query,target_key(bones)):
            return None
        result=cached[2];rows=filtered(result,mode);offset=max(0,page)*PAGE_SIZE
        return rows[offset:offset+PAGE_SIZE],offset+PAGE_SIZE<len(rows),result

    @staticmethod
    def resource_row(path):
        return {'kind': 'resource', 'path': path, 'name': PurePosixPath(path).name}

    def folders(self, folder, text, extension, offset):
        # SQLite's primary-key range restricts work to this exact subtree.
        # '/' is followed by '0' in binary collation, so this is a prefix range.
        folder = folder.strip('/')
        prefix = folder+'/' if folder else ''
        where = []
        args = []
        if prefix:
            where.append('path>=? AND path<?')
            args.extend((prefix, folder+'0'))
        if extension:
            where.append('ext=?')
            args.append(extension)
        for term in words(text):
            where.append('instr(folded,?)>0')
            args.append(term)
        sql = ('SELECT DISTINCT CASE WHEN instr(substr(path,?), \'/\')>0 '
               'THEN substr(path,1,?+instr(substr(path,?), \'/\')-1)||\'/\' '
               'ELSE path END AS child FROM files')
        if where:
            sql += ' WHERE '+ ' AND '.join(where)
        sql += ' ORDER BY child LIMIT ? OFFSET ?'
        rows = self.catalog.db.execute(sql, (len(prefix)+1,len(prefix),len(prefix)+1,*args,PAGE_SIZE+1,offset)).fetchall()
        result = []
        for (path,) in rows[:PAGE_SIZE]:
            if path.endswith('/'):
                path = path[:-1]
                result.append(dict(kind='folder', path=path, name=PurePosixPath(path).name))
            else:
                result.append(self.resource_row(path))
        return result, len(rows)>PAGE_SIZE

    def detail(self, row):
        if row['kind'] not in ('resource', 'costume'):
            return {}
        self.catalog.parts.clear()
        entry, _ = self.catalog.resolve(row['path'])
        return self.catalog.inspect(entry) if entry is not None else {'status': 'not indexed'}

    def suggest_animation_reference(self, family):
        """A unique conventional base-model filename is only a suggestion."""
        if not family:return ''
        tail='/chr_'+family.casefold().replace(' ','_')+'_01_rig_realtime.mmb'
        rows=self.catalog.db.execute("SELECT path FROM files WHERE ext='.mmb' AND substr(folded,-?)=? LIMIT 2",(len(tail),tail)).fetchall()
        return rows[0][0] if len(rows)==1 else ''

    def animation_reference(self, path):
        entry,_=self.catalog.resolve(path)
        if entry is None or suffix(entry.path)!='.mmb':
            raise ValueError('Choose an indexed reference MMB path')
        self.catalog.parts.clear()
        detail=self.catalog.inspect(entry)
        if detail['status']!='ready':
            raise ValueError('Reference model: '+detail.get('diagnostic',detail['status']))
        return entry.path,self.catalog.read(entry)

    def animation_info(self, path, bones=None, reference_model=None):
        """Read one selected clip, never scan or decode the entire clip catalogue."""
        from .anim_container import parse, animation_binding
        entry, _ = self.catalog.resolve(path)
        if entry is None or suffix(entry.path) != '.anim':
            raise ValueError('Select an ANIM clip')
        self.catalog.parts.clear()
        detail = self.catalog.inspect(entry)
        if detail['status'] != 'ready':
            raise ValueError(detail.get('diagnostic', detail['status']))
        if sum(c.raw_size for c in entry.chunks) > 16*1024**2:
            raise ValueError('Clip exceeds metadata preview size limit')
        clip = parse(self.catalog.read(entry))
        info = dict(frames=clip.frames, rate=clip.rate, duration=clip.duration, bones=len(clip.names))
        if bones is not None:
            binding = animation_binding(clip,bones)
            info.update(compatible=binding.compatible, extra_source=binding.extra_source,
                        missing_target=binding.missing_target, parent_conflicts=binding.parent_conflicts,
                        identity_wrappers=binding.identity_wrappers)
            if reference_model is not None:
                from .action_plan import costume_projection
                from .mmb24 import headers
                reference_bones,_,_=headers(reference_model[1])
                mapping,excluded=costume_projection(clip,bones,reference_bones)
                info.update(projected_controls=sum(j is not None for j in mapping),excluded_reference=excluded)
        return info

    def review(self, row, *, shop=False, related=True, animations=False, variant='', **kwargs):
        kind = row['kind']
        if kind == 'folder':
            raise ValueError('Open the folder and choose a resource first')
        if kind == 'costume':
            gears = row.get('shop_gears' if shop else 'main_gears', [])
            if not gears:
                # Unavailable metadata or absent shop variant must not prevent raw extraction.
                plan = self.catalog.plan([row['path']], related=False, animations=animations, **kwargs)
                plan['preferred_models'] = []
                plan['default_checked'] = [r['path'] for r in plan['rows'] if r['status']=='ready']
                plan['diagnostics'].append('No decoded gear references for the requested variant; only the costume definition is listed.')
                return plan
            keys = [row['path'], *gears]
            # Gear traversal is essential even if optional folder discovery is off.
            plan = self.catalog.plan(keys, related=True, animations=animations, assembly=True, **kwargs)
            preferred = []
        elif kind == 'character':
            if variant and variant not in row['paths']:
                raise ValueError('The entered model path is not in the selected group')
            preferred = [variant] if variant else preferred_models(row['root'],row['paths'])
            # A single seed discovers the graph candidates for this group.
            # List every indexed model, even when no conventional main exists.
            keys = preferred[:1] or list(row['paths'][:1])
            if not keys:raise ValueError('No model resources in the selected group')
            plan = self.catalog.plan(keys, related=related, animations=animations,
                assembly=related and not variant, extra_models=row['paths'], **kwargs)
        else:
            keys = [row['path']]
            if suffix(row['path']) in ANIMATION_BROWSE_EXTS:
                # A clip/system selection is explicit; do not extract its whole graph closure.
                plan = self.catalog.plan(keys, related=False, animations=True, **kwargs)
                plan['preferred_models'] = []
                plan['default_checked'] = [r['path'] for r in plan['rows'] if r['status']=='ready']
                plan['default_action'] = 'animation' if suffix(row['path'])=='.anim' else 'inspect'
                return plan
            plan = self.catalog.plan(keys, related=related, animations=animations, **kwargs)
            preferred = keys if suffix(row['path']) in MODEL_EXTS else []
        # Plan paths are canonical, including unique case-fold resolutions.
        canonical = {r['path']:r['path'] for r in plan['rows']}
        for r in plan['rows']:
            for key in r.get('requested', []):
                canonical[key]=r['path']
        preferred = list(dict.fromkeys(canonical.get(p,p) for p in preferred))
        from .character_assembly import candidates_for,default_choice,checked_for_choice
        group=[canonical.get(p,p) for p in row.get('paths',())]
        choices=candidates_for(plan,group=group,gears=gears if kind=='costume' else (),root=row.get('root','')) if kind in ('character','costume') and not variant else []
        candidate=default_choice(choices,preferred,costume=kind=='costume',group=group)
        if candidate is not None:
            preferred=candidate['core_models']
        elif choices:
            preferred=[]
            plan['diagnostics'].append('Multiple or unresolved source assembly choices; review model membership and visibility.')
        elif kind=='costume':
            plan['diagnostics'].append('No complete decoded gear assembly; select models manually.')
        elif kind=='character' and not variant:
            plan['diagnostics'].append('No source assembly verified; conventional model suggestion only.' if preferred else 'No default model; select a model manually.')
        ready = {r['path'] for r in plan['rows'] if r['status']=='ready'}
        selected = set(preferred)
        # Do not silently preselect an incomplete multi-model family.
        if not selected.issubset(ready):
            selected.clear()
            plan['diagnostics'].append('Suggested model family incomplete; select any partial import explicitly.')
        explicit = {canonical.get(p,p) for p in keys if suffix(p) not in MODEL_EXTS}
        checked = [r['path'] for r in plan['rows'] if r['status']=='ready' and
                   (suffix(r['path']) not in MODEL_EXTS or r['path'] in selected or r['path'] in explicit)]
        if candidate is not None:
            checked=checked_for_choice(plan,candidate)
        elif choices:
            # Do not precheck every alternative's files when the user still
            # needs to choose an assembly. All rows remain manually selectable.
            checked=[p for p in checked if p in explicit]
        plan['assembly_candidates']=choices
        plan['default_assembly']=candidate['id'] if candidate is not None else -1
        plan['preferred_models'] = preferred
        plan['default_action'] = 'import' if (kind in ('costume','character') and any(suffix(r['path'])=='.mmb' for r in plan['rows'])) or (kind=='resource' and suffix(row['path'])=='.mmb') else 'extract'
        plan['default_checked'] = checked
        return plan

    def extract(self, plan, chosen, cache, *, database=False, **kwargs):
        # A cache directory is scoped by original TOC identity, not game name.
        # Windows Python without long-path support fails past MAX_PATH, and deep
        # native paths plus a 64-hex directory exceed it, so scope by a stable prefix.
        output = Path(cache).expanduser().resolve()/self.fingerprint[:16]
        return self.catalog.extract(plan, chosen, output, database=database, **kwargs)
