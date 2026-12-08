import struct
import unittest
from io_snowdrop.bv2 import decode, Table, Record, Special, typed_vector, typed_constants
from io_snowdrop.graph_bindings import blend_bindings
from io_snowdrop.mmb24 import FormatError


def word(x):
    if x<64:return bytes([x*4])
    if x<16384:return struct.pack('<H',x*4+1)
    if x<2**30:return struct.pack('<I',x*4+2)
    return b'\x03'+struct.pack('<I',x)


def fixture(strings,records,root=None):
    words=[x for _,row in records for x in row];tags=bytes(t for t,_ in records)
    root=(len(records)+2)*4+3 if root is None else root
    return b'\xffBV2\x10'+b''.join(map(word,[len(strings),len(tags),sum(bool(t&4) for t in tags),len(words),root]))+b''.join(word(len(s.encode())*2+f) for s,f in strings)+b''.join(s.encode()+b'\0' for s,_ in strings)+b''.join(map(word,words))+tags


class BV2Tests(unittest.TestCase):
    def test_table_and_scalar_tags(self):
        data=fixture([('key',1),('value',0),('',0)],[(48,[1,2,3,4]),(0,[4,1,0xfffffffc,0x3f800001,3,15,2,14])]);d=decode(data)
        self.assertEqual(d.root,Table((-1,1.,Special(0),Record(48,(1,2,3,4))),(('key','value'),)))
        self.assertEqual(d.records[-1].words[-1],14);self.assertEqual(d.strings[1].flag,0)

    def test_contextual_vector_records(self):
        self.assertEqual(typed_vector('float3',Record(64,(1,1,1))),(1.,1.,1.))
        self.assertEqual(typed_vector('quaternion',Record(48,(0,0,0,1))),(0.,0.,0.,1.))
        self.assertEqual(typed_vector('float2',Record(72,(0x3f800000,0xbf800000))),(1.,-1.))
        with self.assertRaises(FormatError):typed_vector('float3',Record(48,(1,2,3,4)))
        with self.assertRaises(FormatError):typed_vector('float3',Record(64,(0xffffffff,0,0)))
        d=decode(fixture([('type',0),('native:Constant',0),('valueType',0),('float3',0),('value',0)],
                         [(64,[1,1,1]),(0,[0,3,2,18,34,10,26,15])]))
        self.assertEqual(typed_constants(d),[{'object_index':4,'value_type':'float3','tag':64,'words':[1,1,1],'value':(1.,1.,1.)}])
        self.assertEqual(d.records[0],Record(64,(1,1,1)))

    def test_bounds_and_trailing(self):
        data=fixture([('key',1)],[(0,[0,1,2,4])])
        for n in range(len(data)):
            with self.subTest(n=n),self.assertRaises(FormatError):decode(data[:n])
        with self.assertRaises(FormatError):decode(data+b'\0')

    def test_bad_references(self):
        for v in (42,15,999):
            with self.subTest(v=v),self.assertRaises(FormatError):decode(fixture([],[(0,[1,0,v])]))
        with self.assertRaises(FormatError):decode(fixture([],[(0,[0,0])],root=0))

    def test_unknown_and_flagged(self):
        self.assertEqual(decode(fixture([],[(92,[1,2,3,4]),(0,[1,0,15])])).flagged_count,1)
        with self.assertRaisesRegex(FormatError,'unsupported BV2 record'):decode(fixture([],[(112,[1])]))

    def test_nested_graph_bindings(self):
        def t(**kw):return Table((),tuple(kw.items()))
        shape=t(type='prefab:BlendShapes',ModelFile='model.mmb',MeshName='head',BlendShapeNames=Table(('a','b'),()))
        sub=t(nodesById=Table((Special(0),shape),()),connectionsById=Table((Record(48,(42,9,1,1000)),Record(48,(43,8,1,1001))),()))
        root=t(nodesById=Table((),((99,t(graph=sub)),)),connectionsById=Table((),()))
        b=blend_bindings(root)[0];self.assertEqual((b.graph,b.node,b.model,b.mesh,b.names),((99,),1,'model.mmb','head',('a','b')));self.assertEqual(b.incoming[1],(43,8,1,1001))
