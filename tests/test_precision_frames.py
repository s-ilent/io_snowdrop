import copy
import math
import unittest
import numpy as np

from io_snowdrop.bv2 import TaggedFloat, TaggedInt
from io_snowdrop.affine_rig import build_plan,evaluate,precision_frame
from io_snowdrop.mmb24 import Bone,Mesh


class PrecisionFrameTests(unittest.TestCase):
    def test_atom_copy_preserves_original_word_and_storage(self):
        a=TaggedInt(60,0);b=copy.deepcopy(a)
        self.assertEqual((int(b),b.word,b.mode,b.signed_value),(15,60,0,-1))
        f=TaggedFloat(0x3e000001);g=copy.deepcopy(f)
        self.assertEqual(g.word,f.word)
        self.assertEqual(float(f),float(g))

    def test_rest_frames_do_not_change_source_pose_or_skin(self):
        def transform(theta,t,scale):
            c,s=math.cos(theta),math.sin(theta)
            m=np.eye(4);m[:3,:3]=np.array([[c,-s,0],[s,c,0],[0,0,1]])@np.diag(scale)
            m[:3,3]=t
            return tuple(m.T.reshape(-1))
        bones=[Bone('root',transform(.71,(1.,2.,3.),(2.,.9,1.3)),-1,65535),
               Bone('child',transform(-.24,(.2,.1,.3),(1.,1.2,.8)),0,65535)]
        bind=transform(.38,(.3,.1,.2),(.9,1.1,1.2))
        mesh=Mesh('test',[(.2,.3,.4)],[],[],[],[],[],[((1,1.),)],((bind,1),),{}, {})
        for compensated in (False,True):
            a,am,ag=build_plan(bones,[mesh],['root','child'],compensate_scale=compensated)
            b,bm,bg=build_plan(bones,[mesh],['root','child'],compensate_scale=compensated,precision_frames=True)
            ap,askin=evaluate(a);bp,bskin=evaluate(b)
            np.testing.assert_allclose(ag,bg,atol=1e-12)
            np.testing.assert_allclose(ap[:2],bp[:2],atol=1e-12)
            np.testing.assert_allclose(askin[am[0][1]],bskin[bm[0][1]],atol=1e-12)
            for n in b:
                self.assertTrue(np.all(np.isin(n.rest[:3,:3],(-1.,0.,1.))))
                self.assertAlmostEqual(np.linalg.det(n.rest[:3,:3]),1.)
