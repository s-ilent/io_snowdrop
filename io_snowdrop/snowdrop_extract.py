"""Strict payload extraction for observed WEST v43 codec 19 archives.
Uses libzstd through ctypes; does not reconstruct DDS headers or guess other codecs.
"""
import argparse, ctypes as C, ctypes.util, fnmatch, json, hashlib, os, tempfile
from pathlib import Path, PurePosixPath
from .snowdrop_archive import read_table, entries, archive_name

class ExtractError(ValueError): pass
class Zstd:
    def __init__(self):
        name=ctypes.util.find_library('zstd')
        if not name: raise ExtractError('libzstd not found; install the Zstandard shared library')
        self.lib=C.CDLL(name)
        for name,args,ret in [('ZSTD_decompress',[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t],C.c_size_t),('ZSTD_findFrameCompressedSize',[C.c_void_p,C.c_size_t],C.c_size_t),('ZSTD_isError',[C.c_size_t],C.c_uint)]:
            fn=getattr(self.lib,name);fn.argtypes=args;fn.restype=ret
    def decode(self,b,size):
        if size>512*1024**2: raise ExtractError('chunk exceeds safety limit')
        frame=self.lib.ZSTD_findFrameCompressedSize(b,len(b))
        if self.lib.ZSTD_isError(frame) or frame!=len(b): raise ExtractError('not exactly one Zstandard frame')
        out=C.create_string_buffer(size); n=self.lib.ZSTD_decompress(out,size,b,len(b))
        if self.lib.ZSTD_isError(n) or n!=size: raise ExtractError('Zstandard decoded size mismatch')
        return out.raw

def decode_chunk(c, data, zstd):
    if len(data)!=c.stored_size: raise ExtractError('short archive read')
    if c.codec is None:
        if len(data)!=c.raw_size: raise ExtractError('raw size mismatch')
        return data
    if c.codec!=19: raise ExtractError(f'unsupported codec {c.codec}')
    if not c.pages: return zstd.decode(data,c.raw_size)
    out=[];pos=0;remaining=c.raw_size
    for page in c.pages:
        n=min(remaining,65536); stored=page or n
        if n<=0 or pos+stored>len(data): raise ExtractError('invalid page range')
        b=data[pos:pos+stored];pos+=stored;remaining-=n
        out.append(b if stored==n else zstd.decode(b,n))
    if pos!=len(data) or remaining: raise ExtractError('page lengths do not cover chunk')
    return b''.join(out)

def probe_chunk(path, c):
    """Cheap codec-19 frame-boundary check, not full payload validation.

    Sample the first two and last compressed pages using the indexed page
    sizes. Raw pages (stored size equals raw size) have no frame header.
    Never scan for replacement offsets or accept a different archive layout.
    """
    if c.codec != 19:
        return
    if c.pages:
        pos=0;remaining=c.raw_size;compressed=[]
        for i,page in enumerate(c.pages):
            n=min(remaining,65536);stored=page or n
            if n<=0 or stored<0 or pos+stored>c.stored_size:
                raise ExtractError('invalid indexed page range')
            if stored!=n:compressed.append((i,pos,stored))
            pos+=stored;remaining-=n
        if pos!=c.stored_size or remaining:
            raise ExtractError('indexed page lengths do not cover chunk')
    else:
        compressed=[(0,0,c.stored_size)]
    if not compressed:return
    samples=list(dict.fromkeys(compressed[:2]+compressed[-1:]))
    with path.open('rb') as f:
        for index,offset,stored in samples:
            f.seek(c.offset+offset)
            if stored<4 or f.read(4)!=bytes.fromhex('28b52ffd'):
                raise ExtractError(f'{path.name}: expected Zstandard frame at offset {c.offset+offset} (page {index}); archive/index mismatch or damaged payload')


def get_part(root, part):
    name=archive_name(part); matches=[p for p in (root/name,root/name.replace('-','_')) if p.is_file()]
    if len(matches)!=1: raise ExtractError(f'missing or ambiguous archive {name}')
    return matches[0]

def extract_entry(e, root, zstd):
    if e.path.lower().endswith('.dds'): raise ExtractError('DDS header reconstruction not implemented')
    out=[]
    for c in e.chunks:
        p=get_part(root,c.part)
        with p.open('rb') as f:
            if c.offset+c.stored_size>p.stat().st_size: raise ExtractError('chunk outside archive')
            f.seek(c.offset);out.append(decode_chunk(c,f.read(c.stored_size),zstd))
    return b''.join(out)

def safe_output(root,name):
    if '\\' in name or ':' in name: raise ExtractError('unsafe path')
    parts=PurePosixPath(name)
    if parts.is_absolute() or not parts.parts or '..' in parts.parts: raise ExtractError('unsafe path')
    out=root.joinpath(*parts.parts)
    if not out.resolve().is_relative_to(root.resolve()): raise ExtractError('output outside root')
    return out

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('toc',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--archives',type=Path);ap.add_argument('--include',action='append',required=True);ap.add_argument('--report',type=Path,required=True);a=ap.parse_args()
    root=a.archives or a.toc.parent; zstd=Zstd();_,t=read_table(a.toc);report=[]
    for e in entries(t):
        if not any(fnmatch.fnmatchcase(e.path.lower(),pat.lower()) for pat in a.include):continue
        try:
            dst=safe_output(a.out,e.path); raw=extract_entry(e,root,zstd);dst.parent.mkdir(parents=True,exist_ok=True)
            # Never overwrite an existing file; a failed extraction produces no output.
            with dst.open('xb') as f:f.write(raw)
            report.append(dict(path=e.path,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),status='ok'))
        except (ExtractError,OSError) as ex:report.append(dict(path=e.path,status='failed',error=str(ex)))
    a.report.write_text(json.dumps(report,indent=2),encoding='utf-8');print(f'{sum(r["status"]=="ok" for r in report)}/{len(report)} extracted')
if __name__=='__main__':main()
