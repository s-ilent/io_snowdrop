"""Persistent source resource store shared by extractor and Blender; no bpy."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sqlite3
import uuid
import zlib

SCHEMA = 1
DECODER_REVISION = '0.50.1+locpack1+rawanim1+acl10+bv2typed1'


def canonical(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':'))


def pack(value):
    return zlib.compress(canonical(value).encode('utf-8'))


def unpack(value):
    return json.loads(zlib.decompress(value))


def native_path(path):
    if not isinstance(path, str) or any(c in path for c in ('\\', ':', '\0')) or any(p in ('', '.', '..') for p in path.split('/')):
        raise ValueError('invalid native resource path')
    return path


def decode_payload(path, raw, kind, options):
    """Use existing source readers. Derived images are not original SDF bytes."""
    from .dependencies import GRAPH_EXTENSIONS, candidates
    from .mmb24 import FormatError
    ext = PurePosixPath(path).suffix.lower()
    refs = []
    if kind != 'source':
        return {'status': 'derived_only', 'schema': 'snowdrop.derived/1'}, refs
    try:
        if ext == '.mmb':
            from .mmb24 import decode
            doc = {}
            decode(raw, lod=options.get('lod', 0), lod_mode=options.get('lod_mode', 'logical'), source=doc)
            doc['status'] = 'decoded'
        elif ext == '.anim':
            from .animation_source import capture
            doc = capture(raw)
        elif ext == '.serveranim':
            from .serveranim import capture
            doc = capture(raw)
        elif ext == '.mphys':
            from .mphys import capture
            doc = capture(raw)
        elif ext == '.locpack':
            from .locpack import capture
            doc = capture(raw)
        elif ext == '.juice':
            from .juice import capture
            doc = capture(raw)
            refs = doc.get('references', [])
        elif ext in GRAPH_EXTENSIONS:
            from .bv2 import decode, typed_constants
            bv = decode(raw)
            refs = [dict(r, kind='dictionary_candidate') for r in candidates(bv)]
            doc = {'schema': 'snowdrop.bv2.source/1', 'status': 'decoded', 'root_word': bv.root_word,
                   'flagged_count': bv.flagged_count, 'word_count': bv.word_count,
                   'strings': [{'text':s.text,'flag':s.flag} for s in bv.strings],
                   'records': [{'index':i,'tag':r.tag,'words':list(r.words)} for i,r in enumerate(bv.records,3)],
                   'typed_constants': typed_constants(bv)}
            if ext in ('.manimsys','.manimsubsys'):
                from .animation_system import index
                try:doc['animation_graph'] = index(bv)
                except FormatError as exc:doc['animation_graph_diagnostic'] = str(exc)
        else:
            doc = {'schema': 'snowdrop.raw/1', 'status': 'raw_only', 'diagnostic': 'no registered source decoder'}
    except FormatError as exc:
        doc = {'schema': 'snowdrop.raw/1', 'status': 'raw_only', 'diagnostic': str(exc)}
    # Whole-file bytes are stored once in the blob table, not again in JSON.
    doc.pop('raw_base64', None)
    result = []
    for ref in refs:
        result.append(ref)
        if PurePosixPath(ref['path']).suffix.lower() == '.mshader':
            result.append(dict(ref, path=str(PurePosixPath(ref['path']).with_suffix('.mshadergraph')),
                               kind='shadergraph_sidecar_candidate', derived_from=ref['path']))
    return doc, result


class ResourceDatabase:
    """One database per TOC fingerprint; explicit representations and decoder views."""
    def __init__(self, filename, dataset=None, *, readonly=False):
        self.filename = Path(filename).resolve(); self.readonly = readonly
        try:
            self.db = sqlite3.connect(self.filename.as_uri()+'?mode=ro' if readonly else str(self.filename), uri=readonly)
        except sqlite3.Error as exc:
            raise sqlite3.OperationalError(f'Cannot open resource database {self.filename}: {exc}') from exc
        try:
            self.db.row_factory = sqlite3.Row
            self.db.execute('PRAGMA foreign_keys=ON')
            self.db.execute('PRAGMA temp_store=MEMORY')
            version = self.db.execute('PRAGMA user_version').fetchone()[0]
            if version == 0 and not readonly:
                if not dataset:raise ValueError('dataset identity required for new database')
                if self.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchone():raise ValueError('not an empty Snowdrop database')
                with self.db:
                    self.db.executescript('''BEGIN;
CREATE TABLE meta(dataset TEXT NOT NULL);
CREATE TABLE resources(path TEXT PRIMARY KEY, folded TEXT NOT NULL, indexed INTEGER NOT NULL, plan_status TEXT);
CREATE INDEX resource_folded ON resources(folded);
CREATE TABLE blobs(sha TEXT PRIMARY KEY, data BLOB NOT NULL);
CREATE TABLE representations(path TEXT REFERENCES resources(path), kind TEXT, sha TEXT REFERENCES blobs(sha), provenance BLOB, PRIMARY KEY(path,kind));
CREATE TABLE documents(id TEXT PRIMARY KEY, sha TEXT REFERENCES blobs(sha), ext TEXT, revision TEXT, options TEXT, status TEXT, data BLOB);
CREATE TABLE views(path TEXT, kind TEXT, options TEXT, document TEXT REFERENCES documents(id), PRIMARY KEY(path,kind,options), FOREIGN KEY(path,kind) REFERENCES representations(path,kind));
CREATE TABLE edges(document TEXT REFERENCES documents(id), ordinal INTEGER, requested TEXT, folded TEXT, evidence BLOB, PRIMARY KEY(document,ordinal));
CREATE INDEX edge_folded ON edges(folded);
CREATE TABLE plans(id TEXT PRIMARY KEY, data BLOB NOT NULL);
''')
                    self.db.execute('INSERT INTO meta VALUES(?)',(dataset,))
                    self.db.execute('PRAGMA user_version=1')
                version=1
            if version!=SCHEMA:raise ValueError('unsupported Snowdrop resource database schema')
            self.dataset=self.db.execute('SELECT dataset FROM meta').fetchone()[0]
            if dataset is not None and dataset!=self.dataset:raise ValueError('resource database belongs to a different TOC')
        except BaseException:
            self.db.close();raise

    def __enter__(self):return self
    def __exit__(self,*_):self.db.close()

    def _register(self,path,indexed,status=None):
        native_path(path)
        self.db.execute('''INSERT INTO resources VALUES(?,?,?,?) ON CONFLICT(path) DO UPDATE SET
            indexed=max(resources.indexed,excluded.indexed),plan_status=coalesce(excluded.plan_status,resources.plan_status)''',
                        (path,path.casefold(),int(indexed),status))

    def record_plan(self,plan):
        identifier=uuid.uuid4().hex
        with self.db:
            self.db.execute('INSERT INTO plans VALUES(?,?)',(identifier,pack(plan)))
            for row in plan['rows']:
                self._register(row['path'],row.get('match') in ('exact','casefold'),row['status'])
        return identifier

    def put(self,path,raw,*,kind='source',provenance=None,options=None):
        native_path(path); raw=bytes(raw); options={} if options is None else options
        if kind not in ('source','dds_top','dds_full','png_top'):raise ValueError('invalid representation')
        sha=hashlib.sha256(raw).hexdigest(); ext=PurePosixPath(path).suffix.lower(); opts=canonical(options)
        identifier=hashlib.sha256(canonical([sha,ext,kind,DECODER_REVISION,options]).encode()).hexdigest()
        # Preserve bytes before decoding, even if a reader has a bug.
        with self.db:
            self._register(path,True)
            old=self.db.execute('SELECT sha FROM representations WHERE path=? AND kind=?',(path,kind)).fetchone()
            if old and old['sha']!=sha:raise ValueError('representation content conflict: '+path)
            self.db.execute('INSERT OR IGNORE INTO blobs VALUES(?,?)',(sha,raw))
            self.db.execute('INSERT OR IGNORE INTO representations VALUES(?,?,?,?)',(path,kind,sha,pack(provenance or {})))
        if not self.db.execute('SELECT id FROM documents WHERE id=?',(identifier,)).fetchone():
            try:
                doc,refs=decode_payload(path,raw,kind,options);payload=pack(doc)
            except Exception as exc:
                # A decoder failure is distinct from known unsupported source; retry next time.
                return {'sha256':sha,'status':'decoder_error','diagnostic':str(exc)}
            with self.db:
                self.db.execute('INSERT OR IGNORE INTO documents VALUES(?,?,?,?,?,?,?)',
                                (identifier,sha,ext,DECODER_REVISION,opts,doc['status'],payload))
                for i,ref in enumerate(refs):
                    target=native_path(ref['path'])
                    self.db.execute('INSERT OR IGNORE INTO edges VALUES(?,?,?,?,?)',(identifier,i,target,target.casefold(),pack(ref)))
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO views VALUES(?,?,?,?)',(path,kind,opts,identifier))
        row=self.db.execute('SELECT status FROM documents WHERE id=?',(identifier,)).fetchone()
        return {'sha256':sha,'status':row['status'],'document':identifier}

    def resolve(self,path,*,allow_casefold=False):
        exact=self.db.execute('SELECT path FROM resources WHERE path=? AND indexed=1',(path,)).fetchone()
        if exact:return {'status':'exact','path':path}
        matches=[r[0] for r in self.db.execute('SELECT path FROM resources WHERE folded=? AND indexed=1 ORDER BY path',(path.casefold(),))]
        if len(matches)==1:return {'status':'casefold_local' if allow_casefold else 'casefold_candidate','path':matches[0] if allow_casefold else None,'candidates':matches}
        return {'status':'ambiguous' if matches else 'not indexed','path':None,'candidates':matches}

    def search(self,text='',limit=1000):
        return [dict(r) for r in self.db.execute('SELECT * FROM resources WHERE instr(folded,?)>0 ORDER BY path LIMIT ?',(text.casefold(),limit))]

    def representations(self,path):
        return [dict(kind=r['kind'],sha256=r['sha'],provenance=unpack(r['provenance'])) for r in self.db.execute('SELECT * FROM representations WHERE path=? ORDER BY kind',(path,))]

    def raw(self,path,kind='source'):
        row=self.db.execute('SELECT data,blobs.sha FROM representations JOIN blobs USING(sha) WHERE path=? AND kind=?',(path,kind)).fetchone()
        if row is None:raise KeyError((path,kind))
        data=bytes(row['data'])
        if hashlib.sha256(data).hexdigest()!=row['sha']:raise ValueError('resource blob checksum mismatch')
        return data

    def document(self,path,kind='source',options=None):
        row=self.db.execute('SELECT documents.* FROM views JOIN documents ON document=id WHERE path=? AND kind=? AND views.options=?',
                            (path,kind,canonical(options or {}))).fetchone()
        if row is None:return None
        return {'id':row['id'],'revision':row['revision'],'sha256':row['sha'],'status':row['status'],'data':unpack(row['data'])}

    def outgoing(self,path,kind='source',options=None):
        view=self.document(path,kind,options)
        if view is None:return []
        return [dict(unpack(r['evidence']),resolution=self.resolve(r['requested'])) for r in self.db.execute('SELECT * FROM edges WHERE document=? ORDER BY ordinal',(view['id'],))]

    def incoming(self,path):
        # Only count edges resolving to this exact identity; ambiguous case stays unresolved.
        rows=self.db.execute('SELECT views.path,views.kind,views.options,edges.requested,edges.evidence FROM edges JOIN views ON edges.document=views.document WHERE edges.folded=? ORDER BY views.path,edges.ordinal',(path.casefold(),))
        return [dict(source=r['path'],kind=r['kind'],options=json.loads(r['options']),evidence=unpack(r['evidence'])) for r in rows if self.resolve(r['requested'])['path']==path]

    def stats(self):
        return {name:self.db.execute('SELECT count(*) FROM '+name).fetchone()[0] for name in ('resources','representations','blobs','documents','edges','plans')}
