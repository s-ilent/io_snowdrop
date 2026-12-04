import unittest
from dataclasses import replace
from io_snowdrop.mmb24 import Bone, FormatError
from io_snowdrop.rig import shared_skeleton
from test_import import I

class SharedSkeletonTests(unittest.TestCase):
    def setUp(self):
        self.bones=[Bone('root',I,-1,65535),Bone('child',I,0,0)]
        self.other=[Bone('root',I,-1,0),Bone('child',I,0,1)]
        self.inputs=[('body',self.bones,b'B'*48,[]),('hair',self.other,b'A'*48+b'B'*48,[])]
    def test_distinct_auxiliary_indices(self):
        self.assertEqual(shared_skeleton(self.inputs),self.bones)
    def test_core_mismatch(self):
        self.other[1]=replace(self.other[1],parent=-1)
        with self.assertRaises(FormatError):shared_skeleton(self.inputs)
    def test_auxiliary_conflict(self):
        self.inputs[1]=('hair',self.other,b'A'*96,[])
        with self.assertRaises(FormatError):shared_skeleton(self.inputs)
    def test_bad_auxiliary_index(self):
        self.other[1]=replace(self.other[1],auxiliary_index=2)
        with self.assertRaises(FormatError):shared_skeleton(self.inputs)
