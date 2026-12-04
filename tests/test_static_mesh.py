"""Synthetic full resources: new encodings do not require a missing archive."""
import struct
import unittest
from io_snowdrop.mmb24 import decode,headers,FormatError
from io_snowdrop.rig import skin_positions


def static_fixture(uv_format=8, index_mode=0):
    p=lambda fmt,*v:struct.pack('<'+fmt,*v)
    name=lambda s:p('H',len(s))+s.encode()
    identity=[float(i%5==0) for i in range(16)]
    desc=[(11,0,0),(61,4,128),(61,5,128)]
    if uv_format:desc.append((uv_format,7,128))
    stride=8+(8 if uv_format==8 else 4 if uv_format==19 else 0)
    width=4 if index_mode==1 else 2
    geom=b''.join(p('4h',x,y,0,1) for x,y in ((0,0),(32767,0),(0,32767)))
    for uv in ((0,0),(1,0),(0,1)):
        geom+=p('4b4b',0,0,127,-1,127,0,0,127)
        if uv_format==8:geom+=p('2f',*uv)
        elif uv_format==19:geom+=p('2h',*(v*16384 for v in uv))
    geom+=p('3I' if width==4 else '3H',0,1,2)
    prefix=b'MMB\x18'+p('III',0,0,1)+name('locator')+p('16fhH',*identity,-1,65535)+p('II',0,1)
    prefix+=name('static')+p('12fB',*([0.]*12),0)+p('H',len(desc))+b''.join(p('HBB',*d) for d in desc)
    prefix+=p('HHHBI',0,0,0,1,0)
    tail=p('BfBI',1,1.,0,0)+p('B',bool(uv_format))
    if uv_format:tail+=p('f',0. if uv_format==8 else 16384.)
    tail+=p('HHI4I6f',8,stride,index_mode,3,3,len(geom),0,*([0.]*6))
    start=len(prefix)+36+len(tail)
    data=prefix+p('9I',3,3,(24+3*stride)//width,0,24,24+3*stride,start,len(geom),0)+tail+geom
    return data[:4]+p('I',len(data))+data[8:]


class StaticMeshTests(unittest.TestCase):
    def test_static_variants(self):
        for uv in (0,8,19):
            for mode in (0,1):
                with self.subTest(uv=uv,mode=mode):
                    raw=static_fixture(uv,mode);source={}
                    bones,aux,meshes=decode(raw,source=source)
                    m=meshes[0];self.assertEqual(m.triangles,[(0,1,2)])
                    self.assertEqual(m.weights,[(),(),()]);self.assertEqual(m.palette,())
                    self.assertEqual(m.uv_layers,[[(0.,0.),(1.,0.),(0.,1.)]] if uv else [])
                    self.assertEqual(skin_positions(m,[]),m.positions)
                    self.assertEqual(source['sections'][0]['header']['index_width'],4 if mode else 2)
                    ledger={};headers(raw,layout=ledger)
                    self.assertTrue(ledger['lods'][0]['index_base_matches'])

    def test_explicit_prefix_audit_not_import(self):
        raw=static_fixture()
        # Keep full header/property bytes and truncate just primary geometry.
        prefix=raw[:-6]
        # Header's first chunk extent must be present even for a prefix audit.
        prefix=prefix[:4]+struct.pack('<I',len(prefix))+prefix[8:]
        headers(prefix,declared_size=len(raw))
        with self.assertRaises(FormatError):decode(prefix)
        with self.assertRaises(FormatError):headers(prefix,declared_size=len(raw),layout={})
