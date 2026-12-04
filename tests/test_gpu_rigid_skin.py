"""MMB-02: GPU source streams with implicit rigid skinning."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, FormatError, headers
from io_snowdrop.rig import rest_frames
from test_import import fixture


class GPURigidSkinTests(unittest.TestCase):
    def test_rigid_with_morph(self):
        data=fixture(rigid_gpu=True)
        bones,_,hs=headers(data)
        self.assertEqual(hs[0]['source_stride'],28)
        self.assertNotIn((2,0),hs[0]['source'])
        _,_,meshes=decode(data)
        m=meshes[0]
        self.assertEqual(m.weights,[((0,1.),)]*3)
        self.assertEqual(m.morphs['smile'],[(.125,0,0)]*3)
        self.assertEqual(m.positions,[(0,0,0),(1,0,0),(0,1,0)])
        self.assertEqual(m.uv_layers,[[(0,0),(1,0),(0,1)]])
        self.assertEqual(m.triangles,[(0,1,2)])
        rest_frames(bones,meshes)

    def test_invalid_palette_index(self):
        with self.assertRaisesRegex(FormatError,'invalid skin weights'):
            decode(fixture(rigid_gpu=True,rigid_ids=(1,0,0,0)))

    def test_invalid_secondary_indices(self):
        for ids in ((0,1,0,0),(0,0,1,0),(0,0,0,1)):
            with self.subTest(ids=ids),self.assertRaisesRegex(FormatError,'unsupported rigid skin indices'):
                decode(fixture(rigid_gpu=True,rigid_ids=ids))

    def test_morph_w_still_checked(self):
        data=bytearray(fixture(rigid_gpu=True))
        _,_,hs=headers(data)
        h=hs[0];q=h['lods'][0][1];offset=h['source'][9,0][2]
        struct.pack_into('<e',data,q[4]+offset+6,1)
        with self.assertRaisesRegex(FormatError,'unsupported morph data'):
            decode(data)

    def test_truncated_gpu_stream(self):
        with self.assertRaises(FormatError):
            decode(fixture(rigid_gpu=True)[:-1])
