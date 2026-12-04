"""MMB-07: logical selection uses the actual per-section packed map."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, lod_plan, logical_lod_map, FormatError
from test_lod_header import plain_lods


class LogicalLODTests(unittest.TestCase):
    def test_nibble_order_and_unmapped(self):
        self.assertEqual(logical_lod_map(0xf3333210,4),(0,1,2,3,3,3,3,None))
        self.assertEqual(logical_lod_map(0xf0000000,1),(0,0,0,0,0,0,0,None))

    def test_actual_selection_not_clamp(self):
        data=plain_lods(2,0x11111100)
        _,_,hs=headers(data)
        struct.pack_into('<h',data,hs[0]['lods'][1][0][6],8192)
        self.assertEqual(decode(data,1)[2][0].positions[0],(.5,0,0))
        self.assertEqual(decode(data,1,lod_mode='logical')[2][0].positions[0],(0,0,0))
        self.assertEqual(decode(data,7,lod_mode='logical')[2][0].positions[0],(.5,0,0))

    def test_selection_reports_unmapped(self):
        selection=[]
        bones,aux,meshes=decode(plain_lods(),7,lod_mode='logical',selection=selection)
        self.assertEqual(len(bones),1)
        self.assertEqual(meshes,[])
        self.assertEqual(selection,[{'mesh':'mesh','physical_lod':None,'packed_map':0xf3333210}])

    def test_mixed_section_plan(self):
        _,_,a=headers(plain_lods())
        _,_,b=headers(plain_lods(5,0x44443210))
        self.assertEqual(lod_plan(a+b,7,'logical'),[None,4])
        self.assertEqual(lod_plan(a+b,4),[3,4])

    def test_invalid_map(self):
        with self.assertRaisesRegex(FormatError,'LOD map references nonexistent physical record'):
            headers(plain_lods(2,0x11111120))

    def test_invalid_level_and_mode(self):
        for n in (-1,8):
            with self.subTest(n=n),self.assertRaisesRegex(FormatError,'logical LOD unavailable'):
                decode(plain_lods(),n,lod_mode='logical')
        with self.assertRaisesRegex(FormatError,'invalid LOD mode'):
            decode(plain_lods(),0,lod_mode='other')
