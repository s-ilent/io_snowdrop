"""MMB-09: meshlet framing, quantized positions, packed triangles."""
import struct
import unittest
from io_snowdrop.meshlets import decode_meshlets
from io_snowdrop.mmb24 import FormatError
from test_import import pack


def fixture():
    # One meshlet, three vertices, one triangle. Nonzero aggregate offset.
    descriptor=pack('II3he',3<<23,1<<23,16384,0,0,2.)
    unknown=pack('4I',0,1,0,80<<16)
    positions=b''.join(pack('3hH4B',*v,1,0,0,0) for v in ((0,0,0,8),(16384,0,0,7),(0,16384,0,8)))
    shading=bytes(36)
    data=descriptor+unknown+positions+shading+pack('I',0|(1<<10)|(2<<20))
    base=100
    h={'gpu':False,'strides':(12,12),'lods':[((3,3,0,0,0,0,0,0,0),(base,1,base+32,base+68,base+104,0,len(data)))]}
    return bytearray(data),h


class MeshletTests(unittest.TestCase):
    def test_positions_and_triangles(self):
        data,h=fixture();c=decode_meshlets(data,h,0)[0]
        self.assertEqual(c['center'],(1.,0.,0.))
        self.assertEqual(c['positions'],[(1.,0.,0.),(1.5,0.,0.),(1.,1.,0.)])
        self.assertEqual(c['triangles'],[(0,1,2)])
        self.assertEqual(c['skin'],[b'\x01\0\0\0']*3)
        self.assertEqual(c['shading'],[bytes(12)]*3)
        self.assertEqual(c['unknown'],(0,1,0,80<<16))

    def test_invalid_triangle(self):
        data,h=fixture();struct.pack_into('<I',data,104,3)
        with self.assertRaisesRegex(FormatError,'invalid meshlet triangle'):decode_meshlets(data,h,0)

    def test_invalid_exponent(self):
        data,h=fixture();struct.pack_into('<H',data,38,9)
        with self.assertRaisesRegex(FormatError,'position exponent'):decode_meshlets(data,h,0)

    def test_invalid_counts(self):
        data,h=fixture();struct.pack_into('<I',data,0,65<<23)
        with self.assertRaisesRegex(FormatError,'counts/offsets'):decode_meshlets(data,h,0)

    def test_truncation(self):
        data,h=fixture()
        with self.assertRaisesRegex(FormatError,'span outside file'):decode_meshlets(data[:-1],h,0)
