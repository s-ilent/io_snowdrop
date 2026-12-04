import struct
import unittest
from pathlib import Path
from dataclasses import replace
from io_snowdrop.mmb24 import Bone,Mesh,FormatError
from io_snowdrop.skeleton_merge import merge_compatible

I=tuple(float(i%5==0) for i in range(16))
A=struct.pack('<12f',1,0,0,0,1,0,0,0,1,0,0,0)


def fixtures():
    a=[Bone('root',I,-1,0),Bone('hair',I,0,65535),Bone('hand',I,0,65535)]
    b=[Bone('root',I,-1,0),Bone('hand',I,0,65535)]
    mesh=Mesh('glove',[(0,0,0)],[],[],[],[],[],[((1,1.),)],((I,1),),{}, {})
    return [(Path('body'),a,A,[]),(Path('glove'),b,A,[mesh])]


class MergeTests(unittest.TestCase):
    def test_remap_no_mutation(self):
        decoded=fixtures();bones,converted,aux,report=merge_compatible(decoded)
        self.assertEqual([b.name for b in bones],['root','hair','hand'])
        self.assertEqual(report['files'][1]['file_to_canonical'],[0,2])
        self.assertEqual(converted[1][3][0].weights,[((2,1.),)])
        self.assertEqual(converted[1][3][0].palette,((I,2),))
        self.assertEqual(decoded[1][3][0].weights,[((1,1.),)])
        self.assertEqual(decoded[1][3][0].palette,((I,1),))
        self.assertEqual(aux[0],tuple(tuple(I[j*4+i] for j in range(4)) for i in range(4)))

    def test_roundoff_and_conflict(self):
        decoded=fixtures();b=decoded[1][1]
        b[1]=replace(b[1],matrix=I[:1]+(1e-14,)+I[2:])
        self.assertLessEqual(merge_compatible(decoded)[3]['max_local_delta'],1e-10)
        b[1]=replace(b[1],matrix=I[:1]+(.01,)+I[2:])
        with self.assertRaisesRegex(FormatError,'local transform'):merge_compatible(decoded)

    def test_incompatible_names_parents_and_auxiliary(self):
        decoded=fixtures();b=decoded[1][1];b[1]=replace(b[1],name='other')
        with self.assertRaisesRegex(FormatError,'superset'):merge_compatible(decoded)
        decoded=fixtures();b=decoded[0][1];b[2]=replace(b[2],parent=1)
        with self.assertRaisesRegex(FormatError,'parent'):merge_compatible(decoded)
        decoded=fixtures();p,b,_,m=decoded[1];decoded[1]=(p,b,struct.pack('<12f',*([2.]*12)),m)
        with self.assertRaisesRegex(FormatError,'auxiliary transform'):merge_compatible(decoded)
