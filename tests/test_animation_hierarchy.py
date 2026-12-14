import unittest
from types import SimpleNamespace
from dataclasses import replace
import numpy as np
from io_snowdrop.mmb24 import Bone, FormatError
from io_snowdrop.rig import source_globals
from io_snowdrop.animation_hierarchy import animation_hierarchy

def transform(x=0.,y=0.,z=0.):
    m=np.eye(4);m[:3,3]=(x,y,z)
    return tuple(m.T.reshape(-1))

def fixture():
    return [Bone('root',transform(),-1,65535),
            Bone('spine',transform(y=1.),0,65535),
            Bone('head',transform(y=2.),1,65535),
            Bone('arm',transform(x=1.),1,65535)]

class HierarchyTests(unittest.TestCase):
    def test_ancestor_detachment_preserves_bind_pose_and_order(self):
        bones=fixture()
        clip=SimpleNamespace(names=('root','spine','arm','head'),parents=(-1,0,0,0))
        out,report=animation_hierarchy(bones,clip)
        self.assertEqual([b.name for b in out],[b.name for b in bones])
        self.assertEqual([b.parent for b in out],[-1,0,0,0])
        self.assertEqual(bones[2].parent,1)
        np.testing.assert_allclose(source_globals(out),source_globals(bones),atol=1e-10)
        self.assertEqual(len(report['changed_parents']),2)
    def test_reject_incomplete_or_unrelated(self):
        bones=fixture()
        with self.assertRaises(FormatError):
            animation_hierarchy(bones,SimpleNamespace(names=('root','head'),parents=(-1,0)))
        with self.assertRaises(FormatError):
            animation_hierarchy(bones,SimpleNamespace(names=('root','spine','head','arm'),parents=(-1,0,1,2)))
        with self.assertRaises(FormatError):
            animation_hierarchy(bones,SimpleNamespace(names=('root','spine','head','arm'),parents=(-1,0,-1,1)))
