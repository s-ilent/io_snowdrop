import struct, unittest
from snowdrop_dds import Texture
from snowdrop_extract import ExtractError
from stf_mips import PAD, mip_sizes, split_mips, full_dds


class FullMipTests(unittest.TestCase):
    def test_bc7_order(self):
        p=Texture(16,16,98,2,256,False)
        small=[bytes([i])*16 for i in (4,3,2)]
        big=[bytes([1])*64,bytes(256)]
        result=full_dds(p,b''.join(small),big)
        self.assertEqual(struct.unpack_from('<I',result,28)[0],5)
        self.assertEqual(struct.unpack_from('<I',result,108)[0],0x401008)
        self.assertEqual(result[148:],b''.join(big[::-1]+small[::-1]))

    def test_bc1_padding(self):
        p=Texture(16,16,71,2,128,False)
        self.assertEqual(mip_sizes(p),[128,32,8,8,8])
        self.assertEqual(len(full_dds(p,bytes(24)+PAD,[bytes(32),bytes(128)])),128+184)

    def test_unknown_tail(self):
        p=Texture(16,16,71,2,128,False)
        with self.assertRaises(ExtractError):split_mips(p,bytes(32),[bytes(32),bytes(128)])

    def test_short_mip(self):
        p=Texture(16,16,98,2,256,False)
        with self.assertRaises(ExtractError):split_mips(p,bytes(47),[bytes(64),bytes(256)])
        with self.assertRaises(ExtractError):split_mips(p,bytes(48),[bytes(63),bytes(256)])
