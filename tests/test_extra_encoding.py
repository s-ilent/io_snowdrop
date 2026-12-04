import struct
import unittest
from io_snowdrop.mmb24 import Reader, FormatError
from io_snowdrop.mesh_encoding import color_words, float_geometry, has_meshlets


class ExtraEncodingTests(unittest.TestCase):
    def test_counted_color_words(self):
        for n in range(5):
            values=tuple(0xffffffff-i for i in range(n))
            r=Reader(struct.pack('<B'+str(n)+'I',n,*values)+b'X')
            self.assertEqual(color_words(r),values)
            self.assertEqual(bytes(r.take(1)),b'X')
        for raw in (b'\x05',b'\x02\x00'):
            with self.assertRaises(FormatError):color_words(Reader(raw))

    def test_float_geometry(self):
        args=((1.25,-2.5,3.),(0.,0.,1.),(1.,0.,0.,-1.))
        self.assertEqual(float_geometry(*args),args)
        with self.assertRaises(FormatError):float_geometry((float('nan'),0.,0.),args[1],args[2])
        with self.assertRaises(FormatError):float_geometry(args[0],args[1],(1.,0.,0.,0.))

    def test_static_flag_zero_meshlets(self):
        self.assertTrue(has_meshlets(0,2,skinned=False))
        self.assertFalse(has_meshlets(0,0,skinned=False))
