"""MMB-03: count is a byte, including non-GPU flag 0 meshes."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, FormatError
from test_import import fixture, pack


def plain_lods(count=4, lodmap=0xf3333210):
    data=fixture(False)
    marker=pack('IIB',0,1,240)
    # Locate the original count/map using its unique adjacent LOD record.
    record_start=data.index(marker+pack('3I',3,3,0))+len(marker)
    record=struct.unpack_from('<9I',data,record_start)
    start,size=record[6:8]
    tail=bytearray(data[record_start+36:start])
    totals=pack('4I',3,3,size,0)
    off=tail.index(totals)
    tail[off:off+16]=pack('4I',3*count,3*count,size*count,0)
    prefix=data[:record_start-5]+pack('BI',count,lodmap)
    new_start=len(prefix)+36*count+len(tail)
    records=b''.join(pack('9I',*record[:6],new_start+i*size,size,record[8])
                     for i in range(count))
    out=bytearray(prefix+records+tail+data[start:start+size]*count)
    struct.pack_into('<I',out,4,len(out))
    return out


class LODHeaderTests(unittest.TestCase):
    def test_nonzero_low_map_bytes(self):
        data=plain_lods()
        _,_,hs=headers(data)
        self.assertEqual(hs[0]['lodmap'],0xf3333210)
        self.assertEqual(len(hs[0]['lods']),4)
        for lod in range(4):
            _,_,ms=decode(data,lod)
            self.assertEqual(ms[0].metadata['lod'],lod)
            self.assertEqual(ms[0].positions,[(0,0,0),(1,0,0),(0,1,0)])
            self.assertEqual(ms[0].triangles,[(0,1,2)])
        with self.assertRaisesRegex(FormatError,'LOD unavailable'):
            decode(data,4)

    def test_zero_low_map_bytes(self):
        _,_,hs=headers(fixture(False))
        self.assertEqual(hs[0]['lodmap'],0xf0000000)
        self.assertEqual(len(hs[0]['lods']),1)

    def test_invalid_count(self):
        data=plain_lods()
        start=data.index(pack('BI',4,0xf3333210)+pack('3I',3,3,0))
        for n in (0,9):
            malformed=bytearray(data);malformed[start]=n
            with self.subTest(n=n), self.assertRaisesRegex(FormatError,'invalid LOD count'):
                headers(malformed)
