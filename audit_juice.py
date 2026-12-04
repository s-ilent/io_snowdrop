"""Local corpus audit: python audit_juice.py sdf.sdftoc --archives path --report audit.json."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
from snowdrop_archive import read_table,entries
from snowdrop_extract import Zstd,extract_entry,get_part,ExtractError
from io_snowdrop.juice import capture,walk


def audit(toc,root):
    _,table=read_table(toc);zstd=Zstd();parts={};cache={};counts=Counter();roots=Counter()
    types=Counter();references=Counter();physics=set();failures=[]
    for e in entries(table):
        if not e.path.lower().endswith('.juice'):continue
        counts['indexed']+=1
        for c in e.chunks:
            if c.part not in parts:
                try:parts[c.part]=get_part(root,c.part)
                except ExtractError:parts[c.part]=None
        if not all(parts[c.part] is not None for c in e.chunks):continue
        counts['complete_candidates']+=1
        try:raw=extract_entry(e,root,zstd)
        except (ExtractError,OSError) as exc:
            failures.append({'path':e.path,'diagnostic':str(exc)});continue
        counts['extracted']+=1;counts['source_bytes']+=len(raw)
        digest=hashlib.sha256(raw).hexdigest()
        if digest not in cache:
            row=json.loads(json.dumps(capture(raw),allow_nan=False))
            assert base64.b64decode(row['raw_base64'])==raw and row['sha256']==digest
            cache[digest]=row
        row=cache[digest]
        counts[row['status']]+=1
        if row['status']!='decoded':continue
        for r in row['statements']:
            if r['kind']=='block':roots[r['name']]+=1
        for r in walk(row['statements']):
            if r['kind']=='field':
                types[r['value_kind']]+=1
                if r['name']=='myPhysFile':physics.add(r['raw_value'])
            if r['kind']=='block' and r['name']=='PhysFileDescription':counts['physics_descriptions']+=1
        for r in row['references']:references[r['kind']]+=1
    return dict(counts=counts,unique_payloads=len(cache),unique_status=Counter(r['status'] for r in cache.values()),
                root_types=roots,lexical_types=types,reference_kinds=references,
                unique_physics_paths=sorted(physics),failures=failures)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('toc',type=Path)
    p.add_argument('--archives',type=Path);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    report=audit(a.toc,a.archives or a.toc.parent)
    a.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report['counts'],indent=2))
