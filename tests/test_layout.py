import unittest
from io_snowdrop.mmb24 import headers, decode
from io_snowdrop.layout import bounds_fields
from io_snowdrop.presentation import blender_tangent, blender_triangles
from io_snowdrop.coordinates import rig_uses_legacy_axes
from test_import import fixture


class LayoutTests(unittest.TestCase):
    def test_byte_coverage(self):
        for gpu in (True,False):
            data=fixture(gpu);report={};_,_,hs=headers(data,layout=report)
            self.assertEqual(sum(report['totals'].values()),len(data))
            ranges=report['ranges'];self.assertEqual(ranges[0]['start'],0);self.assertEqual(ranges[-1]['end'],len(data))
            self.assertTrue(all(a['end']==b['start'] for a,b in zip(ranges,ranges[1:])))
            self.assertIn('unknown_floats',hs[0]['header_fields'])
            self.assertEqual(report['first_chunk_extent'],len(data))

    def test_bounds(self):
        self.assertEqual(bounds_fields(tuple(range(12))),dict(minimum=(0,1,2),maximum=(3,4,5),origin_radius=6,center=(7,8,9),center_radius=10,horizontal_radius=11))
        self.assertIn('bounds_fields',decode(fixture())[2][0].metadata)

    def test_tangent_conventions(self):
        self.assertEqual(blender_tangent((.25,.5,.75,1)),(-.25,-.75,.5,1))
        self.assertEqual(blender_tangent((.25,.5,.75,-1),True),(.25,.5,.75,1))
        self.assertEqual(decode(fixture())[2][0].metadata['normal_w_values'],(0,))
        self.assertEqual(blender_triangles([(0,1,2)]),[(0,2,1)])
        self.assertEqual(blender_triangles([(0,1,2)],True),[(0,1,2)])
        self.assertTrue(rig_uses_legacy_axes({'source_raw_axes':False}))
        self.assertFalse(rig_uses_legacy_axes({'source_raw_axes':True}))
        self.assertFalse(rig_uses_legacy_axes({'source_raw_axes':False,'source_axis_convention':'reflected_x_v1'}))
