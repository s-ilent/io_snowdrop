import unittest, struct, json, base64
from io_snowdrop.serveranim import capture as sani
from io_snowdrop.animation_system import capture as graph
from io_snowdrop.mmb24 import FormatError

def sani_fixture(mask=3):
    raw=b'SANI'+struct.pack('<IffI',2,60,1/60,2)+b'source.fbx\0MARK'+struct.pack('<I',mask)
    for tag,width,bit in ((b'TRAN',3,1),(b'ROTA',4,2),(b'SCAL',3,4)):
        n=width*(2 if mask&bit else 1)
        raw+=tag+struct.pack('<'+'f'*n,*range(n))
    return raw

def word(x):
    if x<64:return bytes([x*4])
    if x<16384:return struct.pack('<H',x*4+1)
    if x<2**30:return struct.pack('<I',x*4+2)
    return b'\x03'+struct.pack('<I',x)

def graph_fixture():
    strings=['nodesById','connectionsById','art/test.anim']
    rows=[(0,[1,0,18]),(0,[1,1,15,28,15]),(48,[0,3,7,4]),(0,[1,0,23]),(0,[0,2,2,10,19,27])]
    words=[x for _,r in rows for x in r];tags=bytes(t for t,_ in rows)
    return b'\xffBV2\x10'+b''.join(map(word,[len(strings),len(tags),0,len(words),31]))+b''.join(word(len(s)*2) for s in strings)+b''.join(s.encode()+b'\0' for s in strings)+b''.join(map(word,words))+tags

class SourceTests(unittest.TestCase):
    def test_sani_masks(self):
        for mask in range(4):
            raw=sani_fixture(mask);r=json.loads(json.dumps(sani(raw),allow_nan=False));self.assertEqual(r['status'],'decoded');self.assertEqual(base64.b64decode(r['raw_base64']),raw)
            self.assertEqual([len(c['values']) for c in r['sani']['channels']],[2 if mask&1 else 1,2 if mask&2 else 1,1])
            self.assertEqual(r['sani']['source_fbx_path'],'source.fbx')
    def test_sani_invalid(self):
        for raw in (sani_fixture(4),sani_fixture()[:-1],sani_fixture()+b'X',b'bad'):
            r=sani(raw);self.assertEqual(r['status'],'raw_only');self.assertEqual(base64.b64decode(r['raw_base64']),raw)
    def test_graph_identity(self):
        raw=graph_fixture();r=graph(raw);self.assertEqual(r['status'],'graph_indexed',r.get('diagnostic'));self.assertEqual(r['graph']['nodes'],[{'storage':'array','node_id':0,'record_index':3},{'storage':'map','node_id':7,'record_index':3}]);self.assertEqual(r['graph']['connections'][0]['record_index'],5);self.assertEqual(r['graph']['references'][0]['path'],'art/test.anim');self.assertEqual(base64.b64decode(r['raw_base64']),raw)
    def test_graph_invalid(self):
        raw=b'bad';r=graph(raw);self.assertEqual(r['status'],'raw_only');self.assertEqual(base64.b64decode(r['raw_base64']),raw)
