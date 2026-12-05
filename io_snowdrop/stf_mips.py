"""Reassemble the observed STF2 small-to-large mip layout without re-encoding."""
import struct
from .snowdrop_dds import BLOCK_BYTES, check, dds
from .snowdrop_extract import decode_chunk, get_part

PAD = bytes.fromhex('fa7ffa7ffa7ffa7f')


def mip_sizes(p):
    w,h=p.width,p.height
    sizes=[]
    while True:
        sizes.append(((w+3)//4)*((h+3)//4)*BLOCK_BYTES[p.dxgi])
        if w==h==1:
            return sizes
        w,h=max(1,w//2),max(1,h//2)


def split_mips(p, packed, streamed):
    sizes=mip_sizes(p)
    count=p.chunk_index
    check(0<count<len(sizes) and len(streamed)==count,'unsupported mip count')
    check([len(x) for x in streamed]==sizes[:count][::-1],'streamed mip size mismatch')
    off=0; small=[]
    for size in reversed(sizes[count:]):
        check(off+size<=len(packed),'truncated packed mip')
        small.append(packed[off:off+size]);off+=size
    tail=packed[off:]
    check(not tail or (off%16==8 and tail==PAD),'unrecognized packed mip padding')
    return list(reversed(streamed))+list(reversed(small))


def full_dds(p, packed, streamed):
    levels=split_mips(p,packed,streamed)
    top=bytearray(dds(p,levels[0]))
    # DDS flags: DDSD_MIPMAPCOUNT; caps: TEXTURE | COMPLEX | MIPMAP.
    struct.pack_into('<I',top,8,0xA1007)
    struct.pack_into('<I',top,28,len(levels))
    struct.pack_into('<I',top,108,0x401008)
    return bytes(top)+b''.join(levels[1:])


def extract_full(e,p,root,zstd):
    def read(c):
        with get_part(root,c.part).open('rb') as f:
            f.seek(c.offset)
            return decode_chunk(c,f.read(c.stored_size),zstd)
    check(len(e.chunks)==p.chunk_index+2,'unexpected chunk layout')
    return full_dds(p,read(e.chunks[0]),[read(c) for c in e.chunks[1:-1]])
