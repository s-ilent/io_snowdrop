import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, FormatError
from io_snowdrop.gpu_records import triangle_adjacency
from test_import import fixture


class GPUAdjacencyTests(unittest.TestCase):
    def test_incident_triangle(self):
        data=bytearray(fixture());_,_,hs=headers(data);h=hs[0];q=h['lods'][0][1]
        for i in range(3):struct.pack_into('<6H',data,q[1]+16*i+4,0,65535,65535,65535,65535,65535)
        m=decode(data)[2][0]
        self.assertEqual(m.metadata['gpu_adjacency'],{'vertices':3,'triangle_references':3})
        self.assertEqual(triangle_adjacency(data,h,0,m.positions,m.triangles),[(0,)]*3)

    def test_welded_position_not_vertex_id(self):
        data=bytearray(64);struct.pack_into('<6H',data,4,0,65535,65535,65535,65535,65535)
        for i in range(1,4):struct.pack_into('<6H',data,16*i+4,*([65535]*6))
        h={'gpu':True,'lods':[((4,), (0,0,64,0,0,0))]}
        pos=[(0,0,0),(0,0,0),(1,0,0),(0,1,0)]
        self.assertEqual(triangle_adjacency(data,h,0,pos,[(1,2,3)])[0],(0,))
        pos[0]=(2,0,0)
        with self.assertRaisesRegex(FormatError,'triangle not incident'):triangle_adjacency(data,h,0,pos,[(1,2,3)])

    def test_invalid_references(self):
        for row in [(1,65535,65535,65535,65535,65535),(0,0,65535,65535,65535,65535),(65535,0,65535,65535,65535,65535)]:
            data=bytearray(fixture());_,_,hs=headers(data);q=hs[0]['lods'][0][1]
            struct.pack_into('<6H',data,q[1]+4,*row)
            with self.subTest(row=row),self.assertRaisesRegex(FormatError,'GPU adjacency'):decode(data)
