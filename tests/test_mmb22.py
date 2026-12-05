"""MMB-04: version 22 omits auxiliary indices and the auxiliary table."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, FormatError
from io_snowdrop.rig import rest_frames
from test_import import fixture, pack


def version22():
    # Reframe a weighted primary mesh with the older skeleton header.
    data=fixture(False)
    _,_,hs=headers(data)
    record=hs[0]['lods'][0][0]
    start=record[6]
    at=data.index(pack('9I',*record))
    bone_end=16+2+4+64+2  # name "root", matrix, parent; no aux index
    old=data[:bone_end]+data[bone_end+6:]
    out=bytearray(old)
    out[3]=22
    struct.pack_into('<I',out,4,len(out))
    struct.pack_into('<I',out,at-6+24,start-6)
    return bytes(out)


class MMB22Tests(unittest.TestCase):
    def test_version22_header(self):
        bones,aux,hs=headers(version22())
        self.assertEqual(aux,b'')
        self.assertEqual([(b.name,b.parent,b.auxiliary_index) for b in bones],[('root',-1,65535)])
        self.assertEqual(hs[0]['name'],'mesh')
        self.assertEqual(hs[0]['strides'],(16,12))

    def test_geometry_equivalence(self):
        b,a,ms=decode(version22())
        b24,a24,ms24=decode(fixture(False))
        self.assertEqual((b,a),(b24,a24))
        # Absolute source offsets are six bytes earlier in version 22.
        self.assertEqual(ms[0].metadata['primary'][6],ms24[0].metadata['primary'][6]-6)
        for field in ('positions','triangles','normals','tangents','uv_layers','colors','weights','palette','morphs'):
            self.assertEqual(getattr(ms[0],field),getattr(ms24[0],field),field)
        self.assertEqual(rest_frames(b,ms),rest_frames(b24,ms24))

    def test_truncated(self):
        with self.assertRaises(FormatError):decode(version22()[:-1])

    def test_version21_not_accidentally_accepted(self):
        data=bytearray(version22());data[3]=21
        with self.assertRaisesRegex(FormatError,'expected MMB20, MMB22, MMB23 or MMB24'):
            headers(data)
