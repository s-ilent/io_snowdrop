"""Headless backend for the SDF extractor. No Qt or Blender dependency."""
from collections import deque
from pathlib import Path, PurePosixPath
import hashlib
import json
import re
import sqlite3
import uuid

from .snowdrop_archive import Chunk, Entry, read_table, entries, archive_name
from .snowdrop_extract import ExtractError, Zstd, get_part, extract_entry, safe_output, probe_chunk
from . import snowdrop_dds as textures
from .stf_mips import extract_full
from .bv2 import decode
from .dependencies import candidates, GRAPH_EXTENSIONS
from .juice import capture as juice_capture

ANIM_EXTS = {'.anim','.serveranim','.manimsys','.manimsubsys','.manimsyssetuponly',
             '.animationmappinglist','.animconstantmappinglist','.manimevent','.manimeventtrack'}
RELATED_EXTS = GRAPH_EXTENSIONS | ANIM_EXTS | {'.mmb','.bvm','.dds','.mshader','.mmdshader','.juice','.mphys','.fruit','.material'}
MAX_PLAN = 5000
MAX_GRAPH_BYTES = 64*1024*1024


class Cancelled(Exception):
    pass


def check_cancel(cancel):
    if cancel():
        raise Cancelled('Cancelled')


def suffix(path):
    return PurePosixPath(path).suffix.lower()


def chunk_data(c):
    return [c.raw_size,c.stored_size,c.offset,c.part,c.flags,c.codec,c.checksum_candidate,c.pages]


def pack_entry(e):
    return json.dumps([e.type_id,e.metadata_flags,e.metadata_value,[chunk_data(c) for c in e.chunks],e.extra_pairs],separators=(',',':'))


def unpack_entry(path, payload):
    t,f,v,chunks,pairs=json.loads(payload)
    return Entry(path,t,f,v,tuple(Chunk(*c[:7],tuple(c[7])) for c in chunks),tuple(pairs))


class Decoder:
    """Use built-in Zstandard on Python 3.14+, then wheel or libzstd fallback."""
    def __init__(self):
        self.impl=None
        self.stdlib=None

    def decode(self, data, size):
        if not 0 <= size <= 512*1024**2:
            raise ExtractError('chunk exceeds safety limit')
        if self.impl is None and self.stdlib is None:
            try:
                from compression import zstd
                self.stdlib=zstd
            except ImportError:
                try:
                    import zstandard
                    self.impl=zstandard.ZstdDecompressor()
                except ImportError:
                    try:self.impl=Zstd()
                    except ExtractError as exc:
                        raise ExtractError('Zstandard backend unavailable. Install the matching wheel-backed Blender extension or use a Python environment with zstandard/libzstd.') from exc
        if self.stdlib is not None:
            try:
                decoder=self.stdlib.ZstdDecompressor()
                out=decoder.decompress(data,max_length=size+1)
                if len(out)!=size or not decoder.eof or decoder.unused_data:
                    raise ExtractError('Zstandard size mismatch or not exactly one complete frame')
            except self.stdlib.ZstdError as exc:
                raise ExtractError(str(exc)) from exc
            return out
        if isinstance(self.impl,Zstd):
            return self.impl.decode(data,size)
        import zstandard
        try:
            params=zstandard.get_frame_parameters(data)
            if params.content_size not in (zstandard.CONTENTSIZE_UNKNOWN,size):
                raise ExtractError('Zstandard frame size mismatch')
            out=self.impl.decompress(data,max_output_size=size,allow_extra_data=False)
        except zstandard.ZstdError as exc:
            raise ExtractError(str(exc)) from exc
        if len(out)!=size:
            raise ExtractError('Zstandard decoded size mismatch')
        return out


class Catalog:
    """One indexed TOC; sqlite avoids retaining a million Python Entry objects."""
    def __init__(self, toc, root=None, *, progress=lambda *a:None, cancel=lambda:False):
        self.toc=Path(toc).resolve()
        self.root=Path(root or self.toc.parent).resolve()
        try:
            self.db=sqlite3.connect(':memory:',check_same_thread=False)
        except sqlite3.Error as exc:
            raise ExtractError(f'Cannot open in-memory SDF catalogue for {self.toc}: {exc}') from exc
        self.parts={};self.decoder=Decoder()
        self.header_error=None
        try:
            # Index sorting can spill into an inaccessible Windows TEMP directory.
            self.db.execute('PRAGMA temp_store=MEMORY')
            self.header,table=read_table(self.toc)
            try:self.headers=textures.header_records(self.toc,self.header)
            except (ValueError,OSError) as exc:self.headers=[];self.header_error=str(exc)
            self.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            batch=[];self.count=0
            for e in entries(table):
                batch.append((e.path,e.path.casefold(),suffix(e.path),pack_entry(e)));self.count+=1
                if len(batch)==5000:
                    check_cancel(cancel);self.db.executemany('INSERT INTO files VALUES(?,?,?,?)',batch);batch.clear()
                    progress(f'Indexing {self.count:,} resources',0,0)
            self.db.executemany('INSERT INTO files VALUES(?,?,?,?)',batch)
            self.db.execute('CREATE INDEX folded_idx ON files(folded)')
            self.db.execute('CREATE INDEX ext_idx ON files(ext)')
            self.db.commit();check_cancel(cancel)
        except sqlite3.Error as exc:
            self.db.close()
            raise ExtractError(f'Cannot index SDF catalogue for {self.toc} (in-memory SQLite): {exc}') from exc
        except BaseException:
            self.db.close();raise

    def close(self):
        self.db.close()

    def resolve(self, key):
        row=self.db.execute('SELECT path,payload FROM files WHERE path=?',(key,)).fetchone()
        if row:return unpack_entry(*row),'exact'
        rows=self.db.execute('SELECT path,payload FROM files WHERE folded=? LIMIT 2',(key.casefold(),)).fetchall()
        if len(rows)==1:return unpack_entry(*rows[0]),'casefold'
        return None,'ambiguous' if rows else 'not indexed'

    def search(self, text='', extension='.mmb', limit=1000, *, offset=0, named_only=False):
        from .sdf_asset_browser import words
        terms=words(text)
        conditions=[];params=[]
        if extension:conditions.append('ext=?');params.append(extension)
        if named_only:conditions.append("instr('/'||folded,'/maps/')=0")
        for term in terms:
            conditions.append('instr(folded,?)>0');params.append(term)
        where=' WHERE '+' AND '.join(conditions) if conditions else ''
        rows=self.db.execute('SELECT path,payload FROM files'+where+' ORDER BY path LIMIT ? OFFSET ?',
                             (*params,limit+1,offset)).fetchall()
        return [unpack_entry(*r) for r in rows[:limit]],len(rows)>limit

    def characters(self, text='', offset=0, limit=100):
        from .sdf_asset_browser import CharacterIndex
        if not hasattr(self,'_character_index'):
            paths=(r[0] for r in self.db.execute("SELECT path FROM files WHERE ext IN ('.mmb','.bvm')"))
            self._character_index=CharacterIndex(paths)
        return self._character_index.search(text,offset,limit)

    def costumes(self, text='', offset=0, limit=100):
        """Optional named costume view. Missing metadata never hides raw resources."""
        from .costume import parse, label
        from .locpack import capture
        from .sdf_asset_browser import matches
        translations={}
        # Require one indexed English menu package, not a guessed directory prefix.
        menus=self.db.execute("SELECT path,payload FROM files WHERE ext='.locpack' AND folded LIKE '%/english/menus.locpack' LIMIT 2").fetchall()
        locale=unpack_entry(*menus[0]) if len(menus)==1 else None
        if locale is not None:
            try:
                doc=capture(self.read(locale))
                if doc['status']=='decoded' and doc['kind']==6:
                    translations={r['guid'].casefold():r['text'] for r in doc['records']}
            except (ValueError,OSError):pass
        rows=[]
        for path,payload in self.db.execute("SELECT path,payload FROM files WHERE ext='.costume' ORDER BY path"):
            entry=unpack_entry(path,payload)
            try:
                if sum(c.raw_size for c in entry.chunks)>256*1024:
                    raise ExtractError('costume definition too large')
                data=parse(self.read(entry))
                name=label(data,translations) or PurePosixPath(path).stem
                row=dict(data,path=path,name=name,status='decoded',
                         name_source=locale.path if translations.get(data['name_guid']) else path)
            except (ValueError,OSError) as exc:
                row=dict(path=path,name=PurePosixPath(path).stem,status='unavailable',diagnostic=str(exc))
            terms=' '.join([row['name'],path,*row.get('main_gears',[]),*row.get('shop_gears',[])])
            if matches(terms,text):rows.append(row)
        rows.sort(key=lambda r:(r['name'].casefold(),r['path']))
        return rows[offset:offset+limit],len(rows)

    def map_names(self, text='', offset=0, limit=100):
        """TOC-backed authored map-folder labels; no extraction or name guesses."""
        from .asset_metadata import map_aliases, search_aliases
        if not hasattr(self,'_map_aliases'):
            paths=(r[0] for r in self.db.execute("SELECT path FROM files WHERE ext='.txt' AND instr(folded,'/_mapname_')>0"))
            self._map_aliases=map_aliases(paths)
        return search_aliases(self._map_aliases,text,offset,limit)

    def related(self, e, animations=False):
        parts=PurePosixPath(e.path).parts
        character=next((p for p in reversed(parts[:-1]) if p.lower().startswith('chr_')),None)
        if character:
            prefix='/'.join(parts[:parts.index(character)+1])+'/'
        else:
            parent=PurePosixPath(e.path).parent
            if parent.name.lower() in ('rig','models','meshes'):parent=parent.parent
            prefix=str(parent)+'/'
        token=(character or re.split(r'_rig(?:_|$)',PurePosixPath(e.path).stem,1,flags=re.I)[0]).casefold()
        # Exact folder plus named graph/animation candidates elsewhere; never global basename matching.
        exts=sorted(RELATED_EXTS if animations else RELATED_EXTS-ANIM_EXTS)
        marks=','.join('?' for _ in exts)
        sql=f'SELECT path FROM files WHERE ext IN ({marks}) AND (substr(folded,1,?)=? OR (length(?)>=5 AND instr(folded,?)>0)) ORDER BY path LIMIT ?'
        rows=self.db.execute(sql,(*exts,len(prefix),prefix.casefold(),token,token,MAX_PLAN+1)).fetchall()
        paths=[r[0] for r in rows[:MAX_PLAN]]
        if character:
            # Gear graphs frequently use skn_ rather than chr_. These are
            # discovery candidates; exact ModelFile/MeshName targets decide use.
            family=character.casefold().removeprefix('chr_').removeprefix('her_')
            for basename in (f'skn_{family}.mgraphobject',f'skn_{family}_costumeshop.mgraphobject'):
                tail='/'+basename
                gear=self.db.execute("SELECT path FROM files WHERE ext='.mgraphobject' AND substr(folded,-?)=? ORDER BY path LIMIT 3",(len(tail),tail)).fetchall()
                paths.extend(r[0] for r in gear if r[0] not in paths)
        return paths[:MAX_PLAN],len(rows)>MAX_PLAN or len(paths)>MAX_PLAN

    def part(self, part):
        if part not in self.parts:
            try:
                p=get_part(self.root,part)
                self.parts[part]=(p,p.stat().st_size,None)
            except (ValueError,OSError) as exc:self.parts[part]=(None,0,str(exc))
        return self.parts[part]

    def requirements(self,e,mode,bc1):
        if suffix(e.path)!='.dds':return e.chunks,None
        if self.header_error:raise ExtractError(self.header_error)
        p=textures.plan(e,self.headers,allow_bc1=bc1)
        chunks=e.chunks[:-1] if mode=='full' else (e.chunks[p.chunk_index],)
        return chunks,p

    def inspect(self,e,mode='top',bc1=True):
        row={'path':e.path,'status':'ready','parts':[],'missing_parts':[],
             'all_parts':sorted({c.part for c in e.chunks}),
             'raw_bytes':sum(c.raw_size for c in e.chunks),'chunks':[], 'mismatched_parts':[]}
        try:chunks,p=self.requirements(e,mode,bc1)
        except (ValueError,OSError) as exc:
            chunks=None;p=None
            row.update(status='unsupported',diagnostic=str(exc))
        required_ids=None if chunks is None else {id(c) for c in chunks}
        issues=[]
        for i,c in enumerate(e.chunks):
            path,size,error=self.part(c.part)
            required=None if required_ids is None else id(c) in required_ids
            available=path is not None and c.offset+c.stored_size<=size
            diagnostic=error if path is None else (None if available else f'{path.name}: chunk outside file')
            preflight='not checked'
            if required and available and c.codec==19:
                try:
                    probe_chunk(path,c)
                    preflight='sampled'
                except (ValueError,OSError) as exc:
                    preflight='failed';diagnostic=str(exc)
                    row['mismatched_parts'].append(c.part);issues.append(diagnostic)
            row['chunks'].append({'index':i,'part':c.part,'archive':archive_name(c.part),
                'offset':c.offset,'stored_bytes':c.stored_size,'raw_bytes':c.raw_size,
                'codec':c.codec,'required':required,'available':available,'diagnostic':diagnostic,'preflight':preflight})
            if required:
                row['parts'].append(c.part)
                if not available:
                    row['missing_parts'].append(c.part);issues.append(diagnostic)
                if c.codec not in (None,19):issues.append(f'unsupported codec {c.codec}')
        row['parts']=sorted(set(row['parts']))
        row['missing_parts']=sorted(set(row['missing_parts']))
        row['mismatched_parts']=sorted(set(row['mismatched_parts']))
        if p:
            row.update(width=p.width,height=p.height,dxgi=p.dxgi,provisional_format=p.provisional)
        if issues:
            row.update(status='archive mismatch' if row['mismatched_parts'] else 'missing parts' if row['missing_parts'] else 'unsupported',diagnostic='; '.join(sorted(set(issues))))
        return row

    def read(self,e,mode='top',bc1=True):
        if suffix(e.path)!='.dds':return extract_entry(e,self.root,self.decoder)
        _,p=self.requirements(e,mode,bc1)
        raw=extract_full(e,p,self.root,self.decoder) if mode=='full' else textures.extract(e,p,self.root,self.decoder)
        return textures.png(raw) if mode=='png' else raw

    def plan(self, selected, *, related=True, animations=False, mode='top', bc1=True,
             assembly=False, extra_models=(),
             progress=lambda *a:None, cancel=lambda:False):
        self.parts.clear()
        rows={};queue=deque();seen=set();diagnostics=[];used=0;assembly_graphs={};reference_edges={}
        def add(key,reason,depth=0):
            if not animations and suffix(key) in ANIM_EXTS and reason!='selected':return
            e,match=self.resolve(key);path=e.path if e else key
            if path in rows:
                if reason not in rows[path]['reasons']:rows[path]['reasons'].append(reason)
                if key!=path and key not in rows[path]['requested']:rows[path]['requested'].append(key)
                return
            if len(rows)>=MAX_PLAN:
                if 'Plan resource limit reached' not in diagnostics:diagnostics.append('Plan resource limit reached')
                return
            row=self.inspect(e,mode,bc1) if e else {'path':path,'status':match,'parts':[],'missing_parts':[],'raw_bytes':0}
            row.update(reasons=[reason],requested=[key],match=match);rows[path]=row
            if e and related and suffix(path) in GRAPH_EXTENSIONS|{'.juice'} and row['status']=='ready':
                queue.append((e,depth))
        for key in selected:
            check_cancel(cancel);add(key,'selected')
            e,_=self.resolve(key)
            if related and e and suffix(key) in ('.mmb','.bvm'):
                paths,truncated=self.related(e,animations)
                if truncated:diagnostics.append('Related-name candidates truncated for '+key)
                for path in paths:
                    check_cancel(cancel);add(path,'folder/name candidate')
        for key in extra_models:
            check_cancel(cancel);add(key,'model group choice')
        if assembly and related and extra_models:
            # The model's native stem can identify graphs whose folder label
            # differs (e.g. multipart entities or underscore variants).
            from .character_assembly import model_identities
            identities=model_identities(extra_models)
            if identities:
                terms=['instr(folded,?)>0']*len(identities)
                sql="SELECT path FROM files WHERE ext IN ('.mcompoundnode','.mgraphobject') AND ("+' OR '.join(terms)+") ORDER BY path LIMIT ?"
                matches=self.db.execute(sql,(*identities,MAX_PLAN+1)).fetchall()
                if len(matches)>MAX_PLAN:diagnostics.append('Model identity graph candidates truncated')
                for (path,) in matches[:MAX_PLAN]:
                    check_cancel(cancel);add(path,'model identity candidate')
        while queue:
            check_cancel(cancel);e,depth=queue.popleft()
            if e.path in seen:continue
            seen.add(e.path)
            size=sum(c.raw_size for c in e.chunks)
            if depth>16 or len(seen)>512 or size>MAX_GRAPH_BYTES-used:
                diagnostics.append('Graph discovery budget: '+e.path);continue
            progress('Inspecting '+PurePosixPath(e.path).name,len(rows),0)
            try:
                raw=self.read(e);used+=len(raw)
                if suffix(e.path)=='.juice':
                    doc=juice_capture(raw)
                    if doc['status']!='decoded':raise ExtractError(doc.get('diagnostic','unsupported Juice'))
                    refs=[r['path'] for r in doc['references']]
                else:
                    doc=decode(raw);refs=[r['path'] for r in candidates(doc)]
                    if assembly and suffix(e.path) in ('.mcompoundnode','.mgraphobject'):
                        from .character_assembly import inspect_targets
                        try:assembly_graphs[e.path]=inspect_targets(doc.root)
                        except ValueError as exc:diagnostics.append('Assembly graph '+e.path+': '+str(exc))
            except (ValueError,OSError) as exc:
                diagnostics.append(e.path+': '+str(exc));continue
            # Explicit mesh targets are stronger than dictionary candidates.
            # Ensure they remain in the plan even if dictionary extraction changes.
            edges=reference_edges.setdefault(e.path,[])
            for target in assembly_graphs.get(e.path,()):
                edges.append(target['model'])
                add(target['model'],'explicit mesh target in '+e.path,depth+1)
            for ref in refs:
                check_cancel(cancel)
                if not animations and suffix(ref) in ANIM_EXTS:continue
                edges.append(ref)
                add(ref,'reference candidate in '+e.path,depth+1)
                if suffix(ref)=='.mshader':
                    sidecar=str(PurePosixPath(ref).with_suffix('.mshadergraph'))
                    edges.append(sidecar)
                    add(sidecar,'shadergraph sidecar of '+ref,depth+1)
        return {'selected':list(selected),'rows':list(rows.values()),'diagnostics':diagnostics,
                'texture_mode':mode,'allow_bc1':bc1,'include_related':related,'include_animations':animations,
                'assembly_graphs':assembly_graphs,'reference_edges':reference_edges}

    def extract(self, plan, chosen, output, *, database=False, progress=lambda *a:None, cancel=lambda:False):
        if not database:
            return self._extract(plan,chosen,output,progress=progress,cancel=cancel)
        from .resource_database import ResourceDatabase
        output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
        fingerprint='west-sha256:'+hashlib.sha256(self.toc.read_bytes()).hexdigest()
        target=output/'snowdrop-resources.sqlite3';db=None
        try:
            db=ResourceDatabase(safe_output(output,target.name),fingerprint)
            plan_id=db.record_plan(plan)
        except (sqlite3.Error,OSError,ValueError) as exc:
            if db is not None:db.db.close()
            error=f'Cannot initialize resource database {target}: {exc}. Continuing with ordinary file extraction.'
            progress(error,0,0)
            return self._extract(plan,chosen,output,database_error=error,progress=progress,cancel=cancel)
        with db:
            return self._extract(plan,chosen,output,database=db,plan_id=plan_id,progress=progress,cancel=cancel)

    def _extract(self, plan, chosen, output, *, database=None, plan_id=None, database_error=None, progress=lambda *a:None, cancel=lambda:False):
        output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
        chosen=set(chosen);rows=[];done=0;stopped=False
        self.parts.clear()
        for planned in plan['rows']:
            row=dict(planned);rows.append(row)
            if row['path'] not in chosen:
                row['result']='not selected';continue
            if cancel():
                stopped=True;row['result']='cancelled';continue
            done+=1;progress('Extracting '+PurePosixPath(row['path']).name,done,len(chosen))
            dst=None;created=False
            try:
                e,match=self.resolve(row['path'])
                if not e or match!='exact':raise ExtractError('planned identity no longer available')
                status=self.inspect(e,plan['texture_mode'],plan['allow_bc1'])
                if status['status']!='ready':raise ExtractError(status.get('diagnostic',status['status']))
                name=e.path
                if suffix(name)=='.dds' and plan['texture_mode']=='png':name=str(PurePosixPath(name).with_suffix('.png'))
                dst=safe_output(output,name);dst.parent.mkdir(parents=True,exist_ok=True)
                raw=self.read(e,plan['texture_mode'],plan['allow_bc1'])
                if cancel():stopped=True;row['result']='cancelled';continue
                if dst.exists():
                    # Compare against a fresh extraction, not just the name or size.
                    with dst.open('rb') as f:
                        same=all(f.read(min(1024*1024,len(raw)-i))==raw[i:i+1024*1024]
                                 for i in range(0,len(raw),1024*1024)) and not f.read(1)
                    if not same:
                        raise FileExistsError('Existing file differs from requested export; kept unchanged. Choose another output folder: '+str(dst))
                    result='already present'
                else:
                    with dst.open('xb') as f:
                        created=True;f.write(raw)
                    result='extracted'
                row.update(result=result,output=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
                if database is not None:
                    kind={'top':'dds_top','full':'dds_full','png':'png_top'}[plan['texture_mode']] if suffix(e.path)=='.dds' else 'source'
                    try:
                        row['database']=database.put(e.path,raw,kind=kind,provenance={
                            'plan':plan_id,'output':name,'archive_root':str(self.root),'parts':status['parts'],
                            'texture_mode':plan['texture_mode'],'provisional_format':status.get('provisional_format',False)})
                    except Exception as exc:
                        row['database']={'status':'database_error','diagnostic':str(exc)}
            except Exception as exc:
                if created:
                    try:dst.unlink()
                    except OSError as cleanup:row['cleanup_error']=str(cleanup)
                row.update(result='failed',error=str(exc))
        manifest={'schema':'snowdrop.extraction/1','toc':str(self.toc),'archive_root':str(self.root),
                  'selected_models':plan['selected'],'texture_mode':plan['texture_mode'],
                  'diagnostics':plan['diagnostics'],'cancelled':stopped,'files':rows}
        if database is not None:
            manifest.update(resource_database=database.filename.name,database_dataset=database.dataset,database_plan=plan_id)
        if database_error is not None:
            manifest['database_error']=database_error
        dest=output/('snowdrop-extraction-'+uuid.uuid4().hex[:12]+'.json')
        with dest.open('x',encoding='utf-8') as f:json.dump(manifest,f,ensure_ascii=False,indent=2)
        return manifest,dest
