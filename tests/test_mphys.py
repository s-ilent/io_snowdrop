import base64
import hashlib
import json
import struct
import unittest
from io_snowdrop.mphys import capture
from io_snowdrop.resource_inventory import ResourceInventory


def fixture(convex=True):
    p=lambda fmt,*v:struct.pack('<'+fmt,*v)
    tag=lambda name,data,flags:struct.pack('>I',(flags<<30)| (8+len(data)))+name+data
    blob=tag(b'TAG0',tag(b'SDKV',b'20230200',1)+tag(b'DATA',b'\x01\x02',1),0)
    payload=p('I',len(blob))+blob
    primary=b'Shape\0'+p('H3f16fH4f',1,1,2,3,*[float(i%5==0) for i in range(16)],2,4,0,0,0)
    if convex:primary+=p('H',4)+payload+p('I4f',1,1,0,0,-1)
    primary+=p('H6fH',32,-1,-2,-3,1,2,3,65535)
    split=20+len(primary)
    return b'PHYS\x0b\x01\x06\x00'+p('III',split,1,split)+primary+p('H',8)+payload+p('H',65535)


class PhysicsTests(unittest.TestCase):
    def test_variants(self):
        for convex in (False,True):
            raw=fixture(convex);row=json.loads(json.dumps(capture(raw),allow_nan=False))
            self.assertEqual(row['status'],'envelope_decoded',row.get('diagnostic'))
            self.assertEqual(base64.b64decode(row['raw_base64']),raw)
            self.assertEqual(row['sha256'],hashlib.sha256(raw).hexdigest())
            phys=row['physics'];s=phys['shapes'][0]
            self.assertEqual(s['bounds']['max'],[1,2,3]);self.assertEqual(s['secondary_offset'],phys['secondary_start'])
            self.assertEqual(s['convex'] is not None,convex)
            if convex:self.assertEqual(s['convex']['planes'],[[1,0,0,-1]])
            h=phys['secondary_groups'][0]['havok'];d=h['chunks'][1]
            self.assertEqual(raw[d['payload_offset']:d['payload_offset']+d['payload_size']],b'\x01\x02')
    def test_invalid_retained(self):
        valid=fixture()
        for raw in (valid[:-1],valid+b'X',valid.replace(b'SDKV',b'XXXX',1),valid.replace(b'20230200',b'20230100',1),b'bad'):
            row=capture(raw);self.assertEqual(row['status'],'raw_only');self.assertEqual(base64.b64decode(row['raw_base64']),raw)
    def test_casefold_explicit(self):
        inv=ResourceInventory(['art/One.mphys','art/TWO.mphys','art/two.mphys'])
        self.assertEqual(inv.resolve('art/One.mphys')['status'],'exact')
        self.assertIsNone(inv.resolve('art/one.mphys')['resolved'])
        self.assertEqual(inv.resolve('art/one.mphys',allow_casefold=True)['resolved'],'art/One.mphys')
        self.assertEqual(inv.resolve('art/Two.mphys',allow_casefold=True)['status'],'ambiguous')
        self.assertEqual(inv.resolve('art/two.mphys',allow_casefold=True)['status'],'exact')
        self.assertEqual(inv.resolve('art/three.mphys')['status'],'missing')
