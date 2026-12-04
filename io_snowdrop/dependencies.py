"""Bounded, source-only traversal of BV2 resource candidates. Never execute graphs."""
import base64
import hashlib
from collections import deque
from pathlib import Path, PurePosixPath
import re
from .bv2 import decode
from .mmb24 import FormatError

GRAPH_EXTENSIONS = frozenset(('.mcompoundnode', '.mshadergraph', '.mgraphobject',
                              '.mlayer', '.manimsys', '.manimsubsys'))


def resource_path(value):
    """Conservative path syntax, not proof of a semantic reference."""
    if not value or '\\' in value or ':' in value or '\x00' in value:
        return None
    parts = value.split('/')
    if len(parts) < 2 or any(p in ('', '.', '..') for p in parts):
        return None
    if not re.fullmatch(r'\.[A-Za-z][A-Za-z0-9_]{0,31}', PurePosixPath(value).suffix):
        return None
    return value


def candidates(doc):
    """Keep dictionary ordinal and proven table atom uses; opaque words aren't atoms."""
    rows = {i: {'dictionary_index': i, 'path': s.text, 'flag': s.flag, 'uses': []}
            for i, s in enumerate(doc.strings) if resource_path(s.text)}
    for index, record in enumerate(doc.records, 3):
        if record.tag != 0:
            continue
        a, b = record.words[:2]
        for ordinal, word in enumerate(record.words[2:]):
            if word & 3 != 2 or word >> 3 not in rows:
                continue
            role = 'array' if ordinal < a else 'key' if ordinal < a+b else 'value'
            rows[word >> 3]['uses'].append({'record': index, 'word_index': ordinal+2, 'role': role})
    return list(rows.values())


def local_resolver(root):
    """Resolve exact resource paths only; no basename guesses or root escapes."""
    root = Path(root).resolve()
    def resolve(key):
        if resource_path(key) is None:
            return None
        target = root.joinpath(*key.split('/')).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            return None
        return target
    return resolve


def discover(root_key, root_path, resolve, *, max_documents=512,
             max_bytes=64*1024*1024, max_depth=64):
    """Archive graph bytes and records, inventory other files without reading them.

    resolve(key) returns an exact Path or None. The initial root is explicitly
    selected. Non-graph resources are manifest-only, not decoded or embedded.
    Sidecars are derived candidates, not a replacement for a shader reference.
    """
    resources = {}; edges = []; queue = deque([(root_key, Path(root_path), 0)])
    pending = {root_key}; used_bytes = 0; documents = 0
    while queue:
        key, path, depth = queue.popleft()
        row = resources.setdefault(key, {})
        if path is None:
            row['status'] = 'missing'; continue
        row['path'] = str(path)
        try:
            size = path.stat().st_size
            row['size'] = size
            if key != root_key and PurePosixPath(key).suffix.lower() not in GRAPH_EXTENSIONS:
                row['status'] = 'available_manifest_only'; continue
            if depth > max_depth or documents >= max_documents or size > max_bytes-used_bytes:
                row['status'] = 'budget_deferred'; continue
            with path.open('rb') as stream:
                raw = stream.read(max_bytes-used_bytes+1)
            if len(raw) != size:
                row['status'] = 'read_failed'; row['diagnostic'] = 'file size changed or budget exceeded'; continue
        except OSError as exc:
            row.update(status='read_failed', diagnostic=str(exc)); continue
        documents += 1; used_bytes += len(raw)
        row.update(sha256=hashlib.sha256(raw).hexdigest(), raw_base64=base64.b64encode(raw).decode('ascii'))
        try:
            doc = decode(raw)
        except FormatError as exc:
            row.update(status='unsupported', diagnostic=str(exc)); continue
        row.update(status='decoded', root_word=doc.root_word, flagged_count=doc.flagged_count,
                   word_count=doc.word_count, strings=[{'text': s.text, 'flag': s.flag} for s in doc.strings],
                   records=[{'index': i, 'tag': r.tag, 'words': list(r.words)} for i,r in enumerate(doc.records,3)])
        if PurePosixPath(key).suffix.lower() in ('.manimsys','.manimsubsys'):
            from .animation_system import index
            try:
                row['animation_graph']=index(doc)
            except FormatError as exc:
                row['animation_graph_diagnostic']=str(exc)
        for ref in candidates(doc):
            target = ref['path']
            links = [(target, 'dictionary_candidate')]
            if PurePosixPath(target).suffix.lower() == '.mshader':
                links.append((str(PurePosixPath(target).with_suffix('.mshadergraph')), 'shadergraph_sidecar_candidate'))
            for dest, kind in links:
                edges.append(dict(source=key, target=dest, kind=kind, **ref))
                if dest not in pending:
                    pending.add(dest)
                    queue.append((dest, resolve(dest), depth+1))
    return {'schema': 'snowdrop.dependencies/1', 'root': root_key,
            'resources': resources, 'edges': edges, 'graph_bytes': used_bytes,
            'graph_documents_attempted': documents,
            'limits': {'documents': max_documents, 'bytes': max_bytes, 'depth': max_depth}}
