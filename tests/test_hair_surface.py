import unittest
from io_snowdrop.hair_surface import blender_uv_transform, tangent_direction, histogram, wetness, float2_pin
from io_snowdrop.mmb24 import FormatError


class HairSurfaceTests(unittest.TestCase):
    def test_uv_conjugation(self):
        for tiling,offset in (((2.,3.),(.1,.2)),((-1.,.5),(.3,-.4)),((1.,1.),(0.,0.))):
            t,o=blender_uv_transform(tiling,offset)
            for u,v in ((0.,0.),(.2,.7),(1.,1.)):
                self.assertAlmostEqual(t[0]*u+o[0],tiling[0]*u+offset[0])
                self.assertAlmostEqual(t[1]*(1-v)+o[1],1-(tiling[1]*v+offset[1]))

    def test_direction_is_not_normal(self):
        p=(0.,.25,.5,.75);x,y,z=tangent_direction(p)
        self.assertEqual(z,0.);self.assertAlmostEqual(x,2*(.75-128/255))
        self.assertEqual(tangent_direction(p,blender_uv=True),(x,-y,0.))
        self.assertEqual(tangent_direction((0.,128/255,1.,128/255)),(0.,0.,0.))

    def test_histogram_explicit_bias(self):
        self.assertAlmostEqual(histogram(.2,.4,2.,-.5),.6)
        self.assertEqual(histogram(1.,1.,2.,0.),1.)
        self.assertEqual(histogram(0.,.3,-2.,-10.),.3)

    def test_wetness(self):
        c=(.2,.4,.6);r=.5;m=.03
        self.assertEqual(wetness(c,r,m,0.,1.,True),(c,r,m))
        co,ro,mo=wetness(c,r,m,0.,.5)
        self.assertAlmostEqual(ro,.25);self.assertAlmostEqual(mo,.07)
        l=sum(x*y for x,y in zip(c,(.2126,.7152,.0722)))
        for x,y in zip(co,c):self.assertAlmostEqual(x,(l+1.1*(y-l))*.6)
        self.assertEqual(wetness(c,r,m,1.,0.),(co,ro,mo))

    def test_literal_and_dynamic_pin(self):
        row={'inputs':[{'name':'Tiling','value_type':'float2','value':{'tag':72,'words':[1065353216,1073741824]}},{'name':'Offset','source_type':'internal:TypeSelectByLabel'}]}
        self.assertEqual(float2_pin(row,'Tiling'),(1.,2.));self.assertIsNone(float2_pin(row,'Offset'))
        with self.assertRaises(FormatError):float2_pin({'inputs':row['inputs']*2},'Offset')
