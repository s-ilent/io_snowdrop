"""Full synthetic MMB20/24 resources, no game payloads."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, FormatError


def fixture(version, color_count, float_frame=True):
    p=lambda fmt,*v:struct.pack('<'+fmt,*v)
    name=lambda s:p('H',len(s))+s.encode()
    desc=[(6 if float_frame else 11,0,0),(6 if float_frame else 61,4,128),
          (5 if float_frame else 61,5,128)]
    desc += [(14,8,128+i) for i in range(color_count)]+[(19,7,128)]
    stride0=12 if float_frame else 8
    stride1=(28 if float_frame else 8)+4*color_count+4
    vertices=((0,0),(1,0),(0,1))
    geom=b''.join(p('3f',x,y,0) if float_frame else p('4h',x*16384,y*16384,0,2) for x,y in vertices)
    for x,y in vertices:
        geom+=p('3f4f',0,0,1,1,0,0,-1) if float_frame else p('4b4b',0,0,127,-1,127,0,0,-127)
        for i in range(color_count):geom+=p('4B',i*30,x*255,y*255,255)
        geom+=p('2h',x*4096,y*4096)
    geom+=p('3H',0,1,2)
    prefix=b'MMB'+bytes([version])+p('III',0,0,0)
    if version>=24:prefix+=p('I',0)
    prefix+=p('I',1)+name('static')+p('12fB',*([0.]*12),0)+p('H',len(desc))+b''.join(p('HBB',*d) for d in desc)
    prefix+=p('HHHBI',0,0,0,1,0)
    words=tuple(0xffffffff-i for i in range(color_count))
    tail=p('BfB',1,1.,color_count)+p(f'{color_count}I',*words)+p('IBf',0,1,4096.)
    tail+=p('HHI4I',stride0,stride1,0,3,3,len(geom),0)
    if version>=22:tail+=p('6f',*([0.]*6))
    properties=p('II4s',12,0,b'EoPD')
    start=len(prefix)+36+len(tail)+len(properties)
    data=prefix+p('9I',3,3,3*(stride0+stride1)//2,0,3*stride0,3*(stride0+stride1),start,len(geom),0)+tail+properties+geom
    return data[:4]+p('I',len(data))+data[8:]


class FloatColorMeshTests(unittest.TestCase):
    def test_versions_and_color_layers(self):
        for version in (20,24):
            for count in range(5):
                for float_frame in (False,True):
                    with self.subTest(version=version,count=count,float_frame=float_frame):
                        raw=fixture(version,count,float_frame);source={};layout={}
                        _,_,meshes=decode(raw,source=source);mesh=meshes[0]
                        self.assertEqual(mesh.positions,[(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)])
                        self.assertEqual(mesh.normals,[(0.,0.,1.)]*3)
                        self.assertEqual(mesh.tangents,[(1.,0.,0.,-1.)]*3)
                        self.assertEqual(mesh.triangles,[(0,1,2)])
                        self.assertEqual(mesh.colors,[(0.,0.,0.,1.),(0.,1.,0.,1.),(0.,0.,1.,1.)] if count else [])
                        self.assertEqual(len(mesh.extra_colors),max(0,count-1))
                        for i,layer in enumerate(mesh.extra_colors,1):
                            self.assertEqual(layer[1],(i*30/255,1.,0.,1.))
                        h=source['sections'][0]['header']
                        self.assertEqual(len(h['color_words']),count)
                        self.assertEqual(len(h['header_fields']['tail']),0 if version==20 else 6)
                        headers(raw,layout=layout)
                        self.assertEqual(sum(layout['totals'].values()),len(raw))
                        with self.assertRaises(FormatError):decode(raw[:-1])
