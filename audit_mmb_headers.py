"""Audit MMB headers using available first chunks; never emit incomplete meshes."""
import argparse
from collections import Counter
from pathlib import Path
import json

from snowdrop_archive import read_table, entries
from snowdrop_extract import get_part, decode_chunk
from sdf_browser_core import Decoder
from io_snowdrop.mmb24 import headers, FormatError
from io_snowdrop.mesh_encoding import read_indices, uv_value, float_geometry


def audit(toc,root):
    _,table=read_table(toc);parts={};decoder=Decoder();counts=Counter();failures=[];versions=Counter()
    for e in entries(table):
        if not e.path.lower().endswith('.mmb'):continue
        counts['indexed']+=1
        c=e.chunks[0]
        if c.part not in parts:
            try:parts[c.part]=get_part(root,c.part)
            except (ValueError,OSError):parts[c.part]=None
        archive=parts[c.part]
        if archive is None:continue
        try:
            with archive.open('rb') as f:
                f.seek(c.offset);raw=decode_chunk(c,f.read(c.stored_size),decoder)
            counts['first_chunk_available']+=1
            versions[raw[:4].hex()]+=1
            _,_,hs=headers(raw,declared_size=sum(x.raw_size for x in e.chunks))
            counts['headers_accepted']+=1
            for h in hs:
                counts['sections']+=1
                if not h['palette']:counts['static_sections']+=1
                if h['index_width']==4:counts['index32_sections']+=1
                if not h['scales']:counts['zero_uv_sections']+=1
                if h['gpu']:continue
                for j,(p,q) in enumerate(h['lods']):
                    n,ni,_,s0,s1,si,start,size,_=p
                    if start+size>len(raw):continue
                    read_indices(raw,start+si-s0,ni,n,h['index_width'])
                    if h.get('float_geometry'):
                        def get(key,v):
                            fmt,stream,offset,st=h['attrs'][key]
                            return st.unpack_from(raw,start+(s1-s0 if stream else 0)+v*h['strides'][stream]+offset)
                        for v in range(n):
                            float_geometry(get((0,0),v),get((4,0),v),get((5,0),v))
                        counts['float_geometry_records']+=1
                    if len(h.get('color_words',()))>1:counts['multiple_color_records']+=1
                    if raw[3]==20:counts['mmb20_primary_records']+=1
                    for i,scale in enumerate(h['scales']):
                        fmt,stream,offset,st=h['attrs'][(7,i)]
                        for v in range(n):
                            uv_value(fmt,st.unpack_from(raw,start+s1-s0+v*h['strides'][stream]+offset),scale)
                    counts['primary_records_verified']+=1
                    counts['vertices']+=n;counts['triangles']+=ni//3
        except (ValueError,OSError,UnicodeError) as exc:
            failures.append({'path':e.path,'part':c.part,'error':str(exc)})
    return {'counts':counts,'versions':versions,'failures':failures}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('toc',type=Path);p.add_argument('--archives',type=Path);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    report=audit(a.toc,a.archives or a.toc.parent)
    a.report.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report['counts'],indent=2))
