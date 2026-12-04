"""MMB-05: version 23 shares the pre-auxiliary skeleton framing."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, FormatError
from io_snowdrop.rig import rest_frames
from test_import import I, pack, name
from test_mmb22 import version22


def weighted23():
    # Two weight/index sets, six nonzero influences, reversed palette.
    desc=[(11,0,0),(14,2,0),(14,2,1),(15,3,0),(15,3,1),(61,4,128),(61,5,128),(19,7,128)]
    pre=b'MMB\x17'+pack('3I',0,0,6)
    for i in range(6):pre+=name('bone'+str(i))+pack('16fh',*I,i-1)
    pre+=pack('I',1)+name('mesh')+pack('12fBH',*([0]*12),0,len(desc))
    pre+=b''.join(pack('HBB',*d) for d in desc)+pack('HH',0,6)
    pre+=b''.join(pack('16fH',*I,i) for i in reversed(range(6)))+pack('IBI',0,1,0xf0000000)
    s1=72;si=108;size=114
    tail=pack('BfBIBfHHI4I',1,1,0,0,1,4096,24,12,0,3,3,size,0)+pack('6f',*([0]*6))
    start=len(pre)+36+len(tail)
    stream0=b''.join(pack('4h16B',*pos,2,80,60,40,30,25,20,0,0,0,1,2,3,4,5,0,0) for pos in [(0,0,0),(16384,0,0),(0,16384,0)])
    stream1=b''.join(pack('4b4b2h',0,0,127,0,127,0,0,127,*uv) for uv in [(0,0),(4096,0),(0,4096)])
    out=bytearray(pre+pack('9I',3,3,0,0,s1,si,start,size,0)+tail+stream0+stream1+pack('3H',0,1,2))
    struct.pack_into('<I',out,4,len(out))
    return bytes(out)


class MMB23Tests(unittest.TestCase):
    def test_pre_auxiliary_header(self):
        data=bytearray(version22());data[3]=23
        self.assertEqual(decode(data),decode(version22()))

    def test_six_influences(self):
        bones,aux,hs=headers(weighted23())
        self.assertEqual(len(bones),6);self.assertEqual(aux,b'')
        self.assertEqual(hs[0]['strides'],(24,12))
        _,_,meshes=decode(weighted23());m=meshes[0]
        self.assertEqual(m.weights,[tuple((i,w/255) for i,w in enumerate((20,25,30,40,60,80)))]*3)
        self.assertEqual(m.triangles,[(0,1,2)])
        self.assertEqual(len(rest_frames(bones,meshes)[0]),6)

    def test_truncated(self):
        with self.assertRaises(FormatError):decode(weighted23()[:-1])
