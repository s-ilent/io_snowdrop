"""MMB-08: bounded property directory, typed per-mesh records."""
import struct
import unittest
from io_snowdrop.mmb24 import headers,decode,FormatError
from test_import import fixture,pack


def block(tag,body=b'',version=1):
    return b'MMBP'+tag+pack('II',version,len(body)+16)+body


def with_properties(blocks,terminator=b'EoPD'):
    data=fixture(False)
    _,_,hs=headers(data);record=hs[0]['lods'][0][0];start=record[6]
    at=data.index(pack('9I',*record))
    body=b''.join(blocks)+terminator
    directory=pack('II',8+len(body),len(blocks))+body
    out=bytearray(data[:start]+directory+data[start:])
    struct.pack_into('<I',out,4,len(out))
    struct.pack_into('<I',out,at+24,start+len(directory))
    return bytes(out)


class PropertyBlockTests(unittest.TestCase):
    def test_typed_records(self):
        bounds=pack('B4f',1,0,0,1,1)
        box=pack('12f',.5,.5,0,.5,0,0,0,.5,0,0,0,.01)
        data=with_properties([block(b'HRCC'),block(b'RTLO',pack('I',0)),block(b'BNDS',bounds),block(b'BNDV',box)])
        report={};_,_,hs=headers(data,properties=report)
        self.assertEqual([b['tag'] for b in report['blocks']],['HRCC','RTLO','BNDS','BNDV'])
        p=hs[0]['properties'];self.assertEqual(p['uv_bounds'],[(0.,0.,1.,1.)]);self.assertEqual(p['rtlo_word'],0)
        self.assertEqual(p['oriented_bounds']['center'],(.5,.5,0.))
        self.assertEqual(p['oriented_bounds']['half_axes'][0],(.5,0.,0.))
        self.assertEqual(decode(data)[2][0].metadata['properties'],p)

    def test_version_zero_and_absent_optional_blocks(self):
        data=with_properties([block(b'BNDS',pack('B4f',1,0,0,1,1),0)])
        self.assertEqual(set(decode(data)[2][0].metadata['properties']),{'uv_bounds'})

    def test_unknown_tag(self):
        with self.assertRaisesRegex(FormatError,'unsupported MMBP tag'):
            headers(with_properties([block(b'XXXX')]))

    def test_invalid_uv_count_and_extrema(self):
        for body in (pack('B',0),pack('B4f',1,2,0,1,1)):
            with self.subTest(body=body),self.assertRaises(FormatError):
                headers(with_properties([block(b'BNDS',body)]))

    def test_bad_block_lengths_and_duplicates(self):
        for blocks in ([block(b'HRCC',b'x')],[block(b'RTLO',b'')],[block(b'HRCC'),block(b'HRCC')]):
            with self.subTest(blocks=blocks),self.assertRaises(FormatError):headers(with_properties(blocks))

    def test_bad_directory_terminator_and_size(self):
        with self.assertRaisesRegex(FormatError,'terminator'):
            headers(with_properties([block(b'HRCC')],b'XXXX'))
        data=bytearray(with_properties([block(b'HRCC')]))
        struct.pack_into('<I',data,data.index(b'MMBP')-8,999)
        with self.assertRaisesRegex(FormatError,'directory size/count'):headers(data)

    def test_empty_directory_compatibility(self):
        self.assertNotIn('properties',decode(fixture(False))[2][0].metadata)
