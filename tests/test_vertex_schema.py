"""MMB-06: reject unknown or misplaced declarations instead of ignoring them."""
import struct
import unittest
from io_snowdrop.mmb24 import decode, headers, attributes, validate_schema, FormatError
from test_import import fixture, pack


def replace_descriptor(data, old, new):
    data=bytearray(data)
    layout={}
    headers(data,layout=layout)
    declarations=next(r for r in layout['ranges']
                      if r['label'].endswith('vertex declarations and bone palette'))
    start=declarations['start']
    count=struct.unpack_from('<H',data,start)[0]
    for i in range(count):
        offset=start+2+i*4
        if struct.unpack_from('<HBB',data,offset)==old:
            data[offset:offset+4]=pack('HBB',*new)
            return data,offset
    raise AssertionError(f'declaration {old!r} not found')


class VertexSchemaTests(unittest.TestCase):
    def test_unknown_format(self):
        data,offset=replace_descriptor(fixture(),(11,1,0),(99,1,0))
        with self.assertRaisesRegex(FormatError,fr'sample.mmb: physical LOD 0: mesh.*0x{offset:x}:.*format 99, semantic 1, channel 0, stream 0'):
            decode(data,source_name='sample.mmb')

    def test_unknown_gpu_primary_semantic(self):
        data,_=replace_descriptor(fixture(),(11,1,0),(11,99,0))
        with self.assertRaisesRegex(FormatError,'GPU primary.*semantic 99'):
            decode(data)

    def test_wrong_gpu_primary_format_same_width(self):
        data,_=replace_descriptor(fixture(),(11,1,0),(7,1,0))
        with self.assertRaisesRegex(FormatError,'GPU primary.*format 7, semantic 1'):
            decode(data)

    def test_duplicate_descriptor(self):
        data,_=replace_descriptor(fixture(),(11,1,0),(11,0,0))
        with self.assertRaisesRegex(FormatError,'unknown or duplicate descriptor'):
            decode(data)

    def test_missing_uv0_after_channel_move(self):
        data,_=replace_descriptor(fixture(),(19,7,128),(19,7,129))
        with self.assertRaisesRegex(FormatError,'unsupported UV 0 encoding None'):
            decode(data)

    def test_extra_uv_channel(self):
        # UV0 still exists: validate the extra declaration, not a missing UV.
        attrs,_=attributes([(19,7,128),(19,7,129)])
        with self.assertRaisesRegex(FormatError,'GPU primary.*semantic 7, channel 1'):
            validate_schema(attrs,{(7,0):(19,1)},{},'GPU primary',0)

    def test_wrong_plain_format(self):
        data,_=replace_descriptor(fixture(False),(15,3,0),(14,3,0))
        with self.assertRaisesRegex(FormatError,'primary.*format 14, semantic 3'):
            decode(data)
