"""MMB-06: reject unknown or misplaced declarations instead of ignoring them."""
import unittest
from io_snowdrop.mmb24 import decode, FormatError
from test_import import fixture, pack


def replace_descriptor(data, old, new):
    data=bytearray(data)
    key=pack('HBB',*old)
    offset=data.index(key,92)
    data[offset:offset+4]=pack('HBB',*new)
    return data,offset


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

    def test_extra_uv_channel(self):
        data,_=replace_descriptor(fixture(),(19,7,128),(19,7,129))
        with self.assertRaisesRegex(FormatError,'GPU primary.*semantic 7, channel 1'):
            decode(data)

    def test_wrong_plain_format(self):
        data,_=replace_descriptor(fixture(False),(15,3,0),(14,3,0))
        with self.assertRaisesRegex(FormatError,'primary.*format 14, semantic 3'):
            decode(data)
