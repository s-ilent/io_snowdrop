"""Extract a validated highest-resolution DDS mip from observed WEST v43/STF2 textures.

STF2 stores smaller mips first and a separate metadata tail. The optional
full-mip reader reconstructs the observed packed mip layout; the tail is not pixels.
Legacy BC1-format candidates require explicit opt-in. No image channel swizzle.
"""
from dataclasses import dataclass
from pathlib import Path
import argparse, fnmatch, io, json, struct
from .snowdrop_archive import read_table, entries
from .snowdrop_extract import Zstd, decode_chunk, get_part, safe_output, ExtractError

@dataclass(frozen=True)
class Texture:
    width: int
    height: int
    dxgi: int
    chunk_index: int
    size: int
    provisional: bool

BLOCK_BYTES={71:8,72:8,80:8,81:8,98:16,99:16}

def check(ok, message):
    if not ok: raise ExtractError(message)

def header_records(toc, hdr):
    b=Path(toc).read_bytes(); end=hdr['table_offset']; count=hdr['header_word_24']; start=end-152*count
    check(0<count<=65536 and start>=32 and end<=len(b),'invalid texture table')
    result=[]
    for i in range(count):
        record=b[start+152*i:start+152*(i+1)]; size=struct.unpack_from('<I',record)[0]; data=record[4:]
        check((size==76 and data[:4]==b'STF\x02') or (size in (128,148) and data[:4]==b'DDS '),f'unsupported texture header {i}')
        result.append(data)
    return result

def plan(e, records, allow_bc1=False):
    check(e.path.lower().endswith('.dds') and (e.metadata_flags&3) in (1,2) and 0<=e.metadata_value<len(records),'no indexed texture header')
    s=records[e.metadata_value]; check(len(s)==148 and s[:4]==b'STF\x02','not supported STF2')
    dims=int.from_bytes(s[5:10],'little'); w=(dims>>2)&32767; h=(dims>>17)&32767
    check(s[5]&3==1 and dims>>32==0 and w>0 and h>0,'unsupported texture dimensions/type')
    count=s[11]&15; check(1<=count<=14 and len(e.chunks)==count+2,'unsupported mip layout')
    dxgi,dimension,misc,array,misc2=struct.unpack_from('<5I',s,128); provisional=False
    if dxgi==0 and s[4] in (0x1c,0x1d):
        check(allow_bc1,'BC1 candidate requires --allow-bc1');dxgi=72 if s[4]==0x1c else 71;provisional=True
    else:
        check((dimension,misc,array,misc2)==(3,0,1,0) and s[4] in (0x45,0x4b,0x4c) and dxgi in BLOCK_BYTES,'unsupported DX10 texture')
    sizes=tuple((struct.unpack_from('<I',s,16+4*i)[0]&0x7fffff)*16 for i in range(count))
    check(sizes==tuple(c.raw_size for c in e.chunks[1:-1]),'STF mip sizes disagree with TOC')
    def level_size(level):return ((max(1,w>>level)+3)//4)*((max(1,h>>level)+3)//4)*BLOCK_BYTES[dxgi]
    check(sizes==tuple(level_size(i) for i in reversed(range(count))),'mip geometry disagrees with chunk sizes')
    check(e.chunks[-1].raw_size<=64,'unexpected metadata tail')
    return Texture(w,h,dxgi,count,sizes[-1],provisional)

def dds(texture, data):
    check(len(data)==texture.size,'wrong top mip size')
    # DX10 single-level, 2D non-array texture. Explicit linear size, no mip flag.
    legacy=texture.dxgi in (71,72)
    header=[124,0x81007,texture.height,texture.width,texture.size,0,0]+[0]*11+[32,4,0x31545844 if legacy else 0x30315844,0,0,0,0,0]+[0x1000,0,0,0,0]
    extension=b'' if legacy else struct.pack('<5I',texture.dxgi,3,0,1,0)
    return b'DDS '+struct.pack('<31I',*header)+extension+data

def png(data):
    try: from PIL import Image
    except ImportError as exc: raise ExtractError('--png requires Pillow') from exc
    out=io.BytesIO()
    with Image.open(io.BytesIO(data)) as image: image.save(out,format='PNG')
    return out.getvalue()

def extract(e, p, root, zstd):
    c=e.chunks[p.chunk_index]; archive=get_part(root,c.part)
    with archive.open('rb') as f:
        check(c.offset+c.stored_size<=archive.stat().st_size,'top mip outside archive');f.seek(c.offset);raw=decode_chunk(c,f.read(c.stored_size),zstd)
    return dds(p,raw)

def main():
    from dataclasses import asdict
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('toc',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--archives',type=Path);ap.add_argument('--include',action='append',required=True);ap.add_argument('--report',type=Path,required=True);ap.add_argument('--allow-bc1',action='store_true');ap.add_argument('--inventory-only',action='store_true');ap.add_argument('--png',action='store_true');ap.add_argument('--full-mips',action='store_true',help='preserve original mip chain in DDS');a=ap.parse_args()
    if a.full_mips and a.png: ap.error('--full-mips requires DDS output, not PNG')
    hdr,t=read_table(a.toc);records=header_records(a.toc,hdr); z=None if a.inventory_only else Zstd();report=[]
    for e in entries(t):
        if not e.path.lower().endswith('.dds') or not any(fnmatch.fnmatchcase(e.path.lower(),x.lower()) for x in a.include):continue
        row={'path':e.path};report.append(row)
        try:
            p=plan(e,records,a.allow_bc1);row.update(asdict(p),part=e.chunks[p.chunk_index].part,status='planned')
            if not a.inventory_only:
                if a.full_mips:
                    from .stf_mips import extract_full
                    raw=extract_full(e,p,a.archives or a.toc.parent,z)
                else: raw=extract(e,p,a.archives or a.toc.parent,z)
                dst=safe_output(a.out,e.path)
                if a.png: raw=png(raw);dst=dst.with_suffix('.png')
                dst.parent.mkdir(parents=True,exist_ok=True)
                with dst.open('xb') as f:f.write(raw)
                row['status']='extracted'
        except (ExtractError,OSError,NotImplementedError) as ex:row.update(status='failed',error=str(ex))
    a.report.write_text(json.dumps(report,indent=2),encoding='utf-8');print(f'{sum(r["status"]!="failed" for r in report)}/{len(report)} texture plans or extractions succeeded')
if __name__=='__main__':main()
