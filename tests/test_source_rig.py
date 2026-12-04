"""RIG-01/02: file-local inverse references and exact affine deformation."""
import unittest
from io_snowdrop.mmb24 import Bone, Mesh, FormatError
from io_snowdrop.rig import (auxiliary_inverse_binds, inverse_reference, rest_frames,
                             source_globals, skin_positions, mul, difference, rows)
from test_import import I, pack


def matrix(sx=1,sy=1,sz=1,x=0,y=0,z=0):
    return (sx,0,0,0,0,sy,0,0,0,0,sz,0,x,y,z,1)


class SourceRigTests(unittest.TestCase):
    def test_column_major_auxiliary(self):
        bones=[Bone('root',I,-1,1),Bone('child',I,0,0)]
        a=pack('24f',2,0,0,0,3,0,0,0,4,5,6,7,1,0,0,0,1,0,0,0,1,0,0,0)
        m=auxiliary_inverse_binds(bones,a)
        self.assertEqual(m[1],rows(matrix(2,3,4,5,6,7)))
        self.assertEqual(m[0],rows(I))
        self.assertEqual(mul(m[1],inverse_reference(m[1])),rows(I))

    def test_invalid_auxiliary(self):
        bones=[Bone('root',I,-1,0)]
        for data in (b'',bytes(47),pack('12f',float('nan'),*([0]*11))):
            with self.subTest(data=data),self.assertRaises(FormatError):auxiliary_inverse_binds(bones,data)

    def test_small_scale_inverse(self):
        m=rows(matrix(.0001,.0001,.0001,1,2,3))
        self.assertLess(difference(mul(m,inverse_reference(m)),rows(I)),1e-10)

    def test_auxiliary_does_not_override_palette(self):
        bones=[Bone('root',I,-1,65535),Bone('child',I,0,0)]
        mesh=Mesh('mesh',[],[],[],[],[],[],[],((I,0),),{}, {})
        aux={0:rows(matrix(x=9)),1:rows(matrix(x=-2))}
        _,exact,glob,binds=rest_frames(bones,[mesh],auxiliary=aux)
        self.assertEqual(exact[0],rows(I));self.assertEqual(exact[1],rows(matrix(x=2)))
        self.assertEqual(glob[1],rows(I));self.assertEqual(set(binds),{0})

    def test_affine_skin_and_morph(self):
        bones=[Bone('root',matrix(2,3,4,1,0,0),-1,65535),Bone('child',matrix(x=1),0,65535)]
        mesh=Mesh('mesh',[(1.,1.,1.)],[],[],[],[],[],[((0,.25),(1,.75))],((I,0),(matrix(x=-1),1)),{'smile':[(1,0,0)]},{})
        g=source_globals(bones)
        self.assertEqual(skin_positions(mesh,g),[(3.,3.,4.)])
        self.assertEqual(skin_positions(mesh,g,{'smile':.5}),[(4.,3.,4.)])
        with self.assertRaises(FormatError):skin_positions(mesh,g,{'unknown':1})

    def test_per_mesh_inverse_bind(self):
        bone=[Bone('root',I,-1,65535)]
        a=Mesh('a',[(0.,0.,0.)],[],[],[],[],[],[((0,1.),)],((matrix(x=1),0),),{}, {})
        b=Mesh('b',a.positions,[],[],[],[],[],a.weights,((matrix(x=2),0),),{}, {})
        g=source_globals(bone)
        self.assertEqual(skin_positions(a,g),[(1.,0.,0.)]);self.assertEqual(skin_positions(b,g),[(2.,0.,0.)])
