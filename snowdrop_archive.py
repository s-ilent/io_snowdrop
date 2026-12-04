"""Read-only inventory for the observed WEST v0x2B TOC variant.
Structural rules inferred from user-supplied TOC; payload decoding not yet verified.
"""
from __future__ import annotations
import argparse, csv, fnmatch, json, struct, zlib
from collections import Counter
from pathlib import Path
from dataclasses import dataclass, asdict

@dataclass(frozen=True)
class Chunk:
    raw_size:int
    stored_size:int
    offset:int
    part:int
    flags:int
    codec:int|None
    checksum_candidate:int
    pages:tuple[int,...]
@dataclass(frozen=True)
class Entry:
    path:str
    type_id:int
    metadata_flags:int
    metadata_value:int
    chunks:tuple[Chunk,...]
    extra_pairs:tuple[int,...]

def read_table(path):
    b=Path(path).read_bytes()
    if len(b)<144 or b[:4]!=b'WEST': raise ValueError('Not WEST')
    ver,raw,stored,zero,first_candidate,part_count,dds_count=struct.unpack_from('<7I',b,4)
    if ver!=43: raise ValueError(f'Only observed v0x2B supported, got {ver:#x}')
    if not (0<raw<=512*1024**2 and 0<stored<len(b)-48): raise ValueError('Invalid table sizes')
    o=len(b)-48-stored
    if not (b[-48:].startswith(b'massive\0') and b[-8:]==b'ubisoft\0' and b[o:o+2] in (b'\x78\x01',b'\x78\x9c',b'\x78\xda',b'\x78\x5e')): raise ValueError('Unsupported footer or compression')
    d=zlib.decompressobj(); t=d.decompress(b[o:o+stored],raw+1)
    if len(t)!=raw or not d.eof or d.unused_data or d.unconsumed_tail: raise ValueError('Table decompression mismatch')
    return dict(version=ver,raw_table_bytes=raw,stored_table_bytes=stored,table_offset=o,toc_bytes=len(b),header_word_16=zero,header_word_20=first_candidate,header_word_24=part_count,header_word_28=dds_count),t

def entries(t):
    p=0; n=len(t); stack=[]; name=b''
    def get(k):
        nonlocal p
        if k<0 or p+k>n: raise ValueError(f'Truncated at {p:#x}')
        a=t[p:p+k]; p+=k; return a
    def u(k): return int.from_bytes(get(k),'little')
    while True:
        start=p; c=u(1)
        if 1<=c<=31:
            name+=get(c)
            if len(name)>16384: raise ValueError('Excessive path length')
            continue
        if 65<=c<=90:
            flag=c-65; count=flag&15; chunks=[]; extra_pairs=()
            if count:
                type_id=u(4); f=u(1); extra=u(f&3)
                for _ in range(count):
                    d=u(1); sz=u((d&3)+1); codec=None; stored=sz
                    if d&32:
                        codec=u(1); width=u(1)
                        if not 1<=width<=4: raise ValueError(f'Invalid compressed width at {p:#x}')
                        stored=u(width)
                    off=u((d>>2)&7); part=u(2)
                    pages=tuple(u(2) for _ in range((sz+65535)//65536)) if codec is not None and sz>65536 and not d&64 else ()
                    checksum=u(4)
                    chunks.append(Chunk(sz,stored,off,part,d,codec,checksum,pages))
            if flag&16: extra_pairs=tuple(u(2) for _ in range(u(1)))
            if count: yield Entry(name.decode('utf-8','strict'),type_id,f,extra,tuple(chunks),extra_pairs)
            if not stack: break
            target,name=stack.pop()
            if p!=target: raise ValueError(f'Branch boundary {p:#x} != {target:#x}')
            continue
        if c==0: raise ValueError(f'Unexpected zero at {start:#x}')
        target=u(4)
        if not p<target<n: raise ValueError(f'Invalid branch at {start:#x}: {target:#x}')
        stack.append((target,name))
        if len(stack)>512: raise ValueError('Excessive nesting')
    if t[p:]!=b'\0': raise ValueError(f'Unexpected trailing bytes at {p:#x}')

def archive_name(part):
    # Naming convention from SnowplowCLI; actual filenames not supplied.
    return f'sdf-{"ABCD"[min(part//1000,3)]}-{part:04d}.sdfdata'

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('toc'); ap.add_argument('--include',action='append',default=[]); ap.add_argument('--csv'); ap.add_argument('--jsonl'); args=ap.parse_args()
    hdr,t=read_table(args.toc); ext=Counter(); parts=set(); codecs=Counter(); raw=stored=count=matched=chunks=0
    import contextlib
    with contextlib.ExitStack() as stack:
        w=None; jf=None
        if args.csv:
            f=stack.enter_context(open(args.csv,'w',newline='',encoding='utf-8'));w=csv.writer(f);w.writerow(['path','chunk','part_id','candidate_archive','offset','stored_bytes','raw_bytes','flags','codec','checksum_candidate','page_sizes','metadata_flags','metadata_value','type_id'])
        if args.jsonl: jf=stack.enter_context(open(args.jsonl,'w',encoding='utf-8'))
        for e in entries(t):
            count+=1; ext[Path(e.path).suffix.lower()]+=1
            for c in e.chunks:
                chunks+=1; parts.add(c.part); raw+=c.raw_size; stored+=c.stored_size; codecs[str(c.codec)]+=1
            if args.include and not any(fnmatch.fnmatchcase(e.path.lower(),p.lower()) for p in args.include):continue
            matched+=1
            if jf: jf.write(json.dumps(asdict(e),ensure_ascii=False)+'\n')
            if w:
                for i,c in enumerate(e.chunks):w.writerow([e.path,i,c.part,archive_name(c.part),c.offset,c.stored_size,c.raw_size,c.flags,c.codec,c.checksum_candidate,';'.join(map(str,c.pages)),e.metadata_flags,e.metadata_value,e.type_id])
    print(json.dumps(dict(**hdr,files=count,chunks=chunks,part_ids=len(parts),raw_payload_bytes=raw,stored_payload_bytes=stored,codecs=codecs,extensions=ext,matched=matched),indent=2))
if __name__=='__main__':main()
