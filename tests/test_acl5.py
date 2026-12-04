"""Synthetic ACL5 bitstreams with exact expected samples."""
import struct
import unittest
from io_snowdrop.acl5 import ACL5, hash32, bit_read, quat, local_matrix, open_clip, bound_locals
from io_snowdrop.mmb24 import FormatError


def fixture(segmented=False, raw=False):
    # R and S default; T animated. Two samples per segment, one 3-bit
    # quantized track, then one segment-constant track when segmented.
    ns=2 if segmented else 1;frames=ns*2
    b=bytearray(32)
    def append(x):
        at=len(b);b.extend(x);return at
    starts=append(struct.pack('<3I',0,2,0xffffffff)) if segmented else 65535
    sh=append(bytes(ns*16))
    d=append(struct.pack('<I',0xa0000000));k=append(struct.pack('<I',0xa0000000))
    cr=append(struct.pack('<6f',1,2,3,7,7,7))
    for j in range(ns):
        fmt=append(bytes([0 if j else 18 if raw else 1]));sr=append(struct.pack('<3H',65535,0,65535) if j else bytes([0,0,0,255,255,255])) if segmented else 0xffffffff
        # [0,1,7], [7,1,0] MSB first, 18 bits total.
        payload=int('000001111111001000'+'000000',2).to_bytes(3,'big')
        if raw:payload=struct.pack('>6f',-1.,.25,3.,4.,-.5,6.)
        at=append(payload) if not j else 0xffffffff
        struct.pack_into('<4I',b,sh+16*j,0 if j else 96 if raw else 9,fmt,sr,at)
    struct.pack_into('<HH8BIf6H',b,0,1,ns,4,3,3,7,7 if segmented else 0,1,1,0,frames,60.,starts,sh,d,k,65535,cr)
    tail=struct.pack('<IHBB',0xac10ac10,5,0,0)+b
    return struct.pack('<II',len(tail)+8,hash32(tail))+tail


class ACL5Tests(unittest.TestCase):
    def test_bit_order(self):
        self.assertEqual(bit_read(bytes([0b01011010,0b11000000]),5,5),11)

    def test_default_and_quantized(self):
        a=ACL5(fixture());self.assertEqual(a.sample(0),(((0.,0.,0.,1.),(1.,3.,10.),(1.,1.,1.)),))
        self.assertEqual(a.sample(1)[0][1],(8.,3.,3.))

    def test_segment_constant(self):
        a=ACL5(fixture(True));self.assertEqual(a.sample(2)[0][1],(8.,2.,10.));self.assertEqual(a.sample(3),a.sample(2))
        self.assertEqual(a.sample(1)[0][1],(8.,3.,3.))

    def test_hash_and_range(self):
        data=bytearray(fixture());data[-1]^=1
        with self.assertRaisesRegex(FormatError,'hash mismatch'):ACL5(data)
        a=ACL5(fixture())
        for n in (-1,2):
            with self.assertRaisesRegex(FormatError,'frame outside'):a.sample(n)

    def test_raw_float_samples_ignore_ranges(self):
        a=ACL5(fixture(raw=True));self.assertEqual(a.sample(0)[0][1],(-1.,.25,3.));self.assertEqual(a.sample(1)[0][1],(4.,-.5,6.))

    def test_drop_w_overshoot(self):
        q=quat((1.1,0.,0.));self.assertGreater(q[3],0.);self.assertAlmostEqual(sum(x*x for x in q),1.)

    def test_source_local_and_binding(self):
        from types import SimpleNamespace as N
        clip=N(acl=fixture(),names=('root',),parents=(-1,),frames=2,rate=60.)
        a=open_clip(clip);bones=[N(name='root',parent=-1),N(name='extra',parent=0)]
        m=local_matrix((0,0,0,1),(1,3,10),(1,2,3))
        self.assertEqual(m,((1,0,0,1),(0,2,0,3),(0,0,3,10),(0,0,0,1)))
        self.assertEqual(bound_locals(clip,a,0,bones,[None,'default'])[1],'default')
        self.assertEqual(bound_locals(clip,a,0,bones,[None,'default'])[0],local_matrix(*a.sample(0)[0]))
        clip.frames=3
        with self.assertRaisesRegex(FormatError,'dimensions disagree'):open_clip(clip)
