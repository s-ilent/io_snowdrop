import io, struct, unittest, tempfile
from pathlib import Path
from snowdrop_dds import Texture, plan, dds, header_records, png
from snowdrop_archive import Entry, Chunk
from snowdrop_extract import ExtractError


def fixture(fmt=0x4b, dxgi=98, size=16):
    # 16x16, two independently streamed mips (8x8 and 16x16).
    h=bytearray(148);h[:4]=b'STF\x02';h[4]=fmt
    h[5:10]=((16<<2)|(16<<17)|1).to_bytes(5,'little');h[11]=0xd2
    chunks=[Chunk(s,s,0,1,0,None,0,()) for s in [size*3,size*4,size*16,19]]
    for i,c in enumerate(chunks[1:-1]):struct.pack_into('<I',h,16+4*i,0x20800000|(c.raw_size//16))
    if dxgi:struct.pack_into('<5I',h,128,dxgi,3,0,1,0)
    return Entry('test.dds',0,1,0,tuple(chunks),()),[bytes(h)]

class DdsTests(unittest.TestCase):
    def test_bc7(self):
        e,r=fixture();p=plan(e,r);self.assertEqual(p,Texture(16,16,98,2,256,False))
        data=dds(p,bytes(p.size));self.assertEqual(len(data),148+256);self.assertEqual(data[:4],b'DDS ');self.assertEqual(struct.unpack_from('<5I',data,128),(98,3,0,1,0))
    def test_bc1_opt_in(self):
        e,r=fixture(0x1c,0,8);self.assertRaises(ExtractError,plan,e,r);p=plan(e,r,True);self.assertTrue(p.provisional);self.assertEqual(p.dxgi,72)
    def test_wrong_size(self):
        e,r=fixture();b=bytearray(r[0]);b[16]^=1;self.assertRaises(ExtractError,plan,e,[b]);self.assertRaises(ExtractError,dds,plan(e,r),b'')
    def test_array_rejected(self):
        e,r=fixture();b=bytearray(r[0]);struct.pack_into('<I',b,140,2);self.assertRaises(ExtractError,plan,e,[b])
    def test_index_rejected(self):
        e,r=fixture();self.assertRaises(ExtractError,plan,e,[])
    def test_header_table(self):
        e,r=fixture();b=bytes(32)+struct.pack('<I',76)+r[0]
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'toc';path.write_bytes(b);self.assertEqual(header_records(path,{'table_offset':len(b),'header_word_24':1}),r)
    def test_bc1_header_red_block(self):
        # Independent RGB565 DXT1 block: all texels select red endpoint.
        p=Texture(4,4,71,0,8,False);data=dds(p,struct.pack('<HHI',0xf800,0,0));self.assertEqual(struct.unpack_from('<4I',data,12),(4,4,8,0));self.assertEqual(data[-8:],b'\x00\xf8'+bytes(6))
        try:from PIL import Image
        except ImportError:return
        im=Image.open(io.BytesIO(data));self.assertEqual(im.size,(4,4));self.assertEqual(im.convert('RGB').getpixel((2,2)),(255,0,0))

    def test_png_formats(self):
        try:from PIL import Image
        except ImportError:self.skipTest('optional Pillow unavailable')
        cases=[(71,struct.pack('<HHI',0xf800,0,0),(255,0,0)),(72,struct.pack('<HHI',0xf800,0,0),(255,0,0)),(80,bytes([128,128])+bytes(6),(128,128,128)),(98,bytes.fromhex('c0ff1f000000feff0100000000000000'),(255,1,1))]
        for fmt,block,rgb in cases:
            with self.subTest(dxgi=fmt):
                p=Texture(4,4,fmt,0,len(block),False)
                im=Image.open(io.BytesIO(png(dds(p,block))))
                self.assertEqual(im.convert('RGB').getpixel((2,2)),rgb)
