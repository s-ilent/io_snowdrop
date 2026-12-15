"""Bounded character/gear visibility census from original local WEST archives.

Usage: python tests/corpus_section_visibility.py <archive-dir>
No proprietary data is written. Missing archive parts are counted separately.
"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from io_snowdrop.browser_session import BrowserSession
from io_snowdrop.bv2 import decode, scalar_literal
from io_snowdrop.character_assembly import inspect_targets
from io_snowdrop.graph_bindings import graph_nodes

ar=Path(sys.argv[1])
parts={int(p.stem.rsplit('-',1)[-1]) for p in ar.glob('sdf-A-*.sdfdata')}
session=BrowserSession(ar/'sdf.sdftoc',ar)
try:
    paths=[r[0] for r in session.catalog.db.execute(
        "SELECT path FROM files WHERE ext IN ('.mcompoundnode','.mgraphobject')")]
    paths=[p for p in paths if p.startswith('steambot/graph objects/character/')
           or (p.startswith('steambot/nodes/compounds/') and PurePosixPath(p).name.startswith('chr_'))
           or PurePosixPath(p).name.startswith('skn_')]
    counts=Counter();kinds=Counter();names=Counter();tokens=Counter();bones=Counter()
    failures=[];missing_parts=Counter();prefabs=Counter()
    for p in sorted(set(paths)):
        e,_=session.catalog.resolve(p)
        missing={c.part for c in e.chunks}-parts
        if missing:
            counts['unavailable']+=1;missing_parts.update(missing);continue
        try:
            targets=inspect_targets(decode(session.catalog.read(e)).root)
        except Exception as exc:
            counts['error']+=1;failures.append((p,str(exc)));continue
        counts['parsed']+=1
        for row in targets:
            trace=row['visibility_trace'];kind=trace['kind']
            kinds[kind]+=1;prefabs[row['type']]+=1
            if kind=='literal_bool':tokens[trace['token']]+=1
            if kind=='declared_input':names[trace['input_name']]+=1
            if kind=='skeleton_prop':bones[str(trace['bone'].get('value'))]+=1
    print(json.dumps({'indexed':len(set(paths)),'parts':sorted(parts),'graphs':dict(counts),
        'prefabs':dict(prefabs),'trace_kinds':dict(kinds),'literal_tokens':dict(tokens),
        'declared_input_names':dict(names),'prop_bone_names':dict(bones),
        'missing_parts':dict(missing_parts),'errors':failures},sort_keys=True))
    assert not failures,failures[:3]
    assert kinds['literal_bool'] and kinds['declared_input'] and kinds['skeleton_prop']
    # Specific original source compound; keep the legacy vs candidate scalar
    # reading separate rather than asserting engine arithmetic.
    e,_=session.catalog.resolve('steambot/nodes/compounds/character_prop_visibility_by_skeleton.mcompoundnode')
    if {c.part for c in e.chunks}.issubset(parts):
        raw=session.catalog.read(e);ns=graph_nodes(decode(raw).root)
        value=ns[3384].get('value')
        print(json.dumps({'compound_sha256':hashlib.sha256(raw).hexdigest(),
            'threshold_word':hex(value.word),'legacy_float':float(value),
            'compact_candidate':scalar_literal(value)}))
finally:session.close()
