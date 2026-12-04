import struct
import unittest
from io_snowdrop.eye_surface import bc1_transparency, eye_mask, parallax_sample,eye_routes
from io_snowdrop.mmb24 import FormatError
from test_native_bindings import t,g


class EyeSurfaceTests(unittest.TestCase):
    def test_bc1_actual_transparency(self):
        blocks=struct.pack('<HHIHHIHHI',0,1,0xffffffff,2,1,0xffffffff,0,1,0)
        self.assertEqual(bc1_transparency(blocks),(2,16))
        with self.assertRaises(FormatError):bc1_transparency(b'bad')

    def test_constant_plane(self):
        kw=dict(scale=.2,distance=1.,max_distance=4.,samples=8.,noise=.3)
        uv,h=parallax_sample((.3,.4),lambda _: .25,(.5,.25,1.),**kw)
        self.assertAlmostEqual(uv[0],.225);self.assertAlmostEqual(uv[1],.4375);self.assertEqual(h,.25)
        self.assertEqual(eye_mask(h),1.);self.assertEqual(eye_mask(1.),0.)
        self.assertEqual(parallax_sample((.3,.4),lambda _:1.,(0,0,0),**kw),((.3,.4),1.))
        self.assertEqual(parallax_sample((.3,.4),lambda _:.25,(0,0,0),**dict(kw,enabled=False)),((.3,.4),1.))
        with self.assertRaises(FormatError):parallax_sample((.3,.4),lambda _:.25,(1,1,0),**kw)

    def test_distance_fade(self):
        uv,h=parallax_sample((.3,.4),lambda _: .5,(1.,0.,1.),scale=.2,distance=3.5,max_distance=4.,samples=4.5)
        self.assertAlmostEqual(uv[0],.25);self.assertEqual(h,.5)
        self.assertEqual(parallax_sample((.3,.4),lambda _: .5,(1.,0.,0.),scale=.2,distance=5.,max_distance=4.,samples=8.),((.3,.4),.5))

    def test_graph_routes(self):
        ns={1:t(type='native:ShaderInputs'),2:t(type='hlsl:Generator_UV0'),3:t(type='hlsl:Sampler2D_v2'),4:t(type='hlsl:Function#snowdrop/coreshaders/nodes/shader/functions/parallax mapping.h'),5:t(type='internal:Compound',name='shd_texture sampler'),6:t(type='internal:Compound',name='shd_texture sampler'),7:t(type='hlsl:Function',code='float3 eyeMask(float aHeight) {return aHeight<1.0 ? 1.0 : 0.0;}'),8:t(type='internal:Reroute')}
        es=[(1,175,3,1),(2,0,4,0),(3,0,4,1),(1,174,4,2),(1,107,5,101),(1,109,6,101),(4,4,6,102),(4,5,8,128),(8,0,7,0)]
        labels={175:'Height',174:'Parallax',107:'Color',109:'Normal'}
        r=eye_routes(g(ns,es),labels);self.assertEqual(r['mask'],'height<1');self.assertEqual(r['samplers'],[dict(node=5,texture='Color',coordinates='sampler_default'),dict(node=6,texture='Normal',coordinates='parallax')])
        self.assertIsNone(eye_routes(g({1:t(type='native:ShaderInputs')},[]),{}))
        with self.assertRaises(FormatError):eye_routes(g(ns,es[:-1]),labels)
