import struct
import unittest
from io_snowdrop.anim_container import parse
from io_snowdrop.acl5 import open_clip
from io_snowdrop.animation_source import capture
from io_snowdrop.mmb24 import FormatError


def fixture():
    pack=lambda fmt,*args:struct.pack('<'+fmt,*args)
    return (b'ANIM'+pack('Iff7I',23,30,1/30,2,0,0,0,0,2,2)
            +pack('6I',0,0,0,1,0,4)+b'TYPE\x24\x24PRNT'+pack('2h',-1,0)
            +b'DTRADROT'+pack('4f',0,0,0,1)+b'DSCA'
            +b'TRAI'+pack('2H',0,1)+b'TRAD'+pack('12f',1,2,3,4,5,6,7,8,9,10,11,12)
            +b'ROTI'+pack('2H',32768,65535)+b'ROTD'
            +b'SCAI'+pack('2H',65535,65535)+b'SCADNAMEa\0b\0PART')


class RawAnimationTests(unittest.TestCase):
    def test_frame_major(self):
        raw=fixture();c=parse(raw);a=open_clip(c)
        self.assertEqual(c.codecs,(0,0,0))
        self.assertEqual(a.sample(0)[1][1],(4,5,6))
        self.assertEqual(a.sample(1)[0],((0,0,0,1),(7,8,9),(1,1,1)))
        self.assertEqual(a.sample(1)[1][1],(10,11,12))
        self.assertEqual(a.states,[1,2,0,0,2,0])
        self.assertEqual(capture(raw)['status'],'raw_banks_decoded')
        with self.assertRaises(FormatError):a.sample(2)

    def test_invalid_selector_and_truncation(self):
        d=bytearray(fixture());struct.pack_into('<H',d,d.index(b'TRAI')+4,2)
        with self.assertRaisesRegex(FormatError,'track bank'):parse(d)
        with self.assertRaises(FormatError):parse(fixture()[:-7])
