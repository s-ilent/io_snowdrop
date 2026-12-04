import struct
import unittest
from io_snowdrop.mmb24 import decode, FormatError
from io_snowdrop.rig import rest_frames, mul, difference

I=(1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.)
def pack(fmt,*args):return struct.pack('<'+fmt,*args)
def name(s):b=s.encode();return pack('H',len(b))+b

def fixture(gpu=True, rigid_gpu=False, rigid_ids=(0,0,0,0)):
    desc=[(11,0,0),(11,1,0),(61,4,0),(61,5,0),(19,7,128)] if gpu else [(11,0,0),(14,2,0),(15,3,0),(61,4,128),(61,5,128),(19,7,128)]
    source=[(11,0,0),(14,2,0),(15,3,0),(7,9,0),(61,4,0),(61,5,0)] if gpu else []
    if rigid_gpu:
        assert gpu
        source.remove((14,2,0))
    prefix=b'MMB\x18'+pack('3I',0,0,1)+name('root')+pack('16fhH',*I,-1,65535)+pack('2I',0,1)
    prefix+=name('mesh')+pack('12fB',*([0]*12),0)+pack('H',len(desc))+b''.join(pack('HBB',*d) for d in desc)+pack('H',len(source))+b''.join(pack('HBB',*d) for d in source)+pack('H16fH',1,*I,0)
    prefix+=pack('IIBBI',0x1000000,0x06000000,0,1,0xf0000000) if gpu else pack('IIB',0,1,240)
    p0=0; p1=0 if gpu else 48; p2=p1+3*(4 if gpu else 12); sz=p2+6
    tail=pack('BfBIBfHHI4I',1,1,0,0,1,4096,24 if gpu else 16,4 if gpu else 12,0,3,3,sz,int(gpu))+(name('smile') if gpu else b'')+pack('6f',*([0]*6))
    offset=len(prefix)+(60 if gpu else 36)+len(tail); header=prefix+pack('9I',3,3,0,p0,p1,p2,offset,sz,0)
    if gpu:header+=pack('6I',0,offset+sz,48,0,offset+sz+48,84 if rigid_gpu else 96)
    positions=[(0,0,0),(16384,0,0),(0,16384,0)]; uv=[(0,0),(4096,0),(0,4096)]
    weight=pack('4B4B',255,0,0,0,0,0,0,0); nt=pack('4b4b',0,0,127,0,127,0,0,127)
    if rigid_gpu:weight=pack('4B',*rigid_ids)
    primary=(b'' if gpu else b''.join(pack('4h',*v,2)+weight for v in positions))+b''.join((b'' if gpu else nt)+pack('2h',*v) for v in uv)+pack('3H',0,1,2)
    secondary=(b''.join(pack('2h6H',*v,*([65535]*6)) for v in uv)+b''.join(pack('4h',*v,2)+weight+pack('4e',.125,0,0,0)+nt for v in positions)) if gpu else b''
    b=bytearray(header+tail+primary+secondary);struct.pack_into('<I',b,4,len(b));return bytes(b)

class ImportTests(unittest.TestCase):
    def test_gpu(self):
        b,_,ms=decode(fixture());m=ms[0];self.assertEqual(m.positions,[(0,0,0),(1,0,0),(0,1,0)]);self.assertEqual(m.triangles,[(0,1,2)]);self.assertEqual(m.morphs['smile'],[(.125,0,0)]*3);self.assertEqual(m.uv_layers,[[(0,0),(1,0),(0,1)]]);self.assertEqual(m.weights,[((0,1),)]*3)
    def test_plain(self):
        _,_,ms=decode(fixture(False));self.assertFalse(ms[0].morphs);self.assertEqual(ms[0].positions[1],(1,0,0))
    def test_bind(self):
        b,_,m=decode(fixture());f,e,g,bind=rest_frames(b,m);self.assertLess(difference(mul(e[0],bind[0]),f[0]),1e-9)
    def test_truncated(self):self.assertRaises(FormatError,decode,fixture()[:-1])
    def test_lod(self):self.assertRaises(FormatError,decode,fixture(),1)
    def test_uv_mismatch(self):
        d=bytearray(fixture());d[-144]^=1;self.assertRaises(FormatError,decode,d)
    def test_morph_nonzero_w(self):
        d=bytearray(fixture());struct.pack_into('<e',d,len(d)-96+22,1);self.assertRaises(FormatError,decode,d)
