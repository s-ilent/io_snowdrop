import struct
import unittest
from io_snowdrop.mmb24 import Reader, FormatError
from io_snowdrop.mesh_encoding import layout_word,has_meshlets,index_width,read_indices,uv_value


class MeshEncodingTests(unittest.TestCase):
    def test_static_word(self):
        r=Reader(bytes.fromhex('02000410323333'))
        self.assertEqual(layout_word(r,skinned=False,gpu=False),2)
        self.assertEqual(r.one('B'),4)
        self.assertEqual(r.one('I'),0x33333210)
        self.assertTrue(has_meshlets(4,2,skinned=False))
        self.assertFalse(has_meshlets(4,0,skinned=False))
        r=Reader(bytes.fromhex('34000200'))
        self.assertEqual(layout_word(r,skinned=True,gpu=False),0x20034)
        self.assertTrue(has_meshlets(4,0x20034,skinned=True))
        self.assertTrue(has_meshlets(0,0x20018,skinned=True))
        self.assertFalse(has_meshlets(0,0x18,skinned=True))
        with self.assertRaises(FormatError):layout_word(r,skinned=False,gpu=True)

    def test_indices(self):
        raw=struct.pack('<3I',0,65536,88766)
        self.assertEqual(index_width(1,False),4)
        self.assertEqual(read_indices(raw,0,3,88767,4),(0,65536,88766))
        self.assertEqual(read_indices(struct.pack('<3H',1,2,0),0,3,3,2),(1,2,0))
        for args in ((raw,0,3,88766,4),(raw,1,3,88767,4),(raw,0,2,88767,4)):
            with self.assertRaises(FormatError):read_indices(*args)
        with self.assertRaises(FormatError):index_width(1,True)

    def test_uv(self):
        self.assertEqual(uv_value(19,(-4,8),4),(-1,2))
        self.assertEqual(uv_value(8,(.25,-1.5),0),(.25,-1.5))
        for args in ((19,(0,0),0),(8,(0,0),1),(8,(float('nan'),0),0),(6,(0,0),0)):
            with self.assertRaises(FormatError):uv_value(*args)
