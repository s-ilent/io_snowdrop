"""MMB-01: non-GPU rigid single-influence vertex records."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, FormatError
from io_snowdrop.rig import rest_frames
from test_import import I, pack, name


def rigid_fixture(ids=((1,0,0,0),(0,0,0,0),(1,0,0,0)), extra_index=False):
    desc=[(11,0,0),(15,3,0),(61,4,128),(61,5,128),(19,7,128)]
    if extra_index: desc.insert(2,(15,3,1))
    prefix=b'MMB\x18'+pack('3I',0,0,2)
    prefix+=name('root')+pack('16fhH',*I,-1,65535)
    prefix+=name('child')+pack('16fhH',*I,0,65535)+pack('2I',0,1)
    prefix+=name('rigid')+pack('12fB',*([0]*12),0)+pack('H',len(desc))
    prefix+=b''.join(pack('HBB',*d) for d in desc)+pack('HH',0,2)
    # Deliberately reversed palette: first byte is a local index, not a skeleton index.
    prefix+=pack('16fH16fH',*I,1,*I,0)+pack('IIB',0,1,240)
    stride=16 if extra_index else 12
    s1=3*stride; si=s1+36; size=si+6
    tail=pack('BfBIBfHHI4I',1,1,0,0,1,4096,stride,12,0,3,3,size,0)+pack('6f',*([0]*6))
    start=len(prefix)+36+len(tail)
    header=prefix+pack('9I',3,3,0,0,s1,si,start,size,0)+tail
    positions=[(0,0,0),(16384,0,0),(0,16384,0)]
    stream0=b''.join(pack('4h4B',*v,2,*row)+(bytes(4) if extra_index else b'') for v,row in zip(positions,ids))
    stream1=b''.join(pack('4b4b2h',0,0,127,0,127,0,0,127,*uv) for uv in [(0,0),(4096,0),(0,4096)])
    out=bytearray(header+stream0+stream1+pack('3H',0,1,2))
    struct.pack_into('<I',out,4,len(out))
    return bytes(out)


class RigidSkinTests(unittest.TestCase):
    def test_palette_remapping(self):
        bones,_,meshes=decode(rigid_fixture())
        m=meshes[0]
        self.assertEqual(m.weights,[((0,1.),),((1,1.),),((0,1.),)])
        self.assertEqual(m.positions,[(0,0,0),(1,0,0),(0,1,0)])
        self.assertEqual(m.triangles,[(0,1,2)])
        self.assertEqual(len(rest_frames(bones,meshes)[0]),2)

    def test_out_of_range(self):
        with self.assertRaisesRegex(FormatError,'invalid skin weights'):
            decode(rigid_fixture(((2,0,0,0),)*3))

    def test_nonzero_secondary_index(self):
        for row in ((0,1,0,0),(0,0,1,0),(0,0,0,1)):
            with self.subTest(row=row),self.assertRaisesRegex(FormatError,'unsupported rigid skin indices'):
                decode(rigid_fixture((row,)*3))

    def test_extra_index_descriptor(self):
        with self.assertRaisesRegex(FormatError,'unsupported rigid skin descriptors'):
            decode(rigid_fixture(extra_index=True))
