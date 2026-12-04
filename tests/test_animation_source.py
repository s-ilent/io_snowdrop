import base64
import hashlib
import json
import struct
import unittest
from io_snowdrop.animation_source import capture
from test_anim_container import fixture as envelope
from test_acl5 import fixture as acl_fixture


def wrapped(acl, frames=2):
    raw = envelope(('root',), (-1,))
    offset = raw.index(b'NAME') - 20
    return raw[:offset] + struct.pack('<I', len(acl)) + acl + raw[offset+20:]


class AnimationSourceTests(unittest.TestCase):
    def test_raw_only_preserves_bytes(self):
        raw = b'unknown\x00\xff'
        row = json.loads(json.dumps(capture(raw), allow_nan=False))
        self.assertEqual(row['status'], 'raw_only')
        self.assertIn('diagnostic', row)
        self.assertEqual(base64.b64decode(row['raw_base64']), raw)
        self.assertEqual(row['sha256'], hashlib.sha256(raw).hexdigest())

    def test_envelope_only(self):
        raw = envelope()
        row = capture(raw)
        self.assertEqual(row['status'], 'envelope_decoded')
        self.assertEqual(row['envelope']['bones'][1]['parent'], 0)
        self.assertEqual(row['envelope']['bones'][0]['scale_selector'], 65535)
        self.assertEqual(base64.b64decode(row['envelope']['part_suffix_base64']), b'PART\0\0\0\0')
        self.assertNotIn('acl', row)

    def test_acl_records_and_exact_raw(self):
        raw = wrapped(acl_fixture())
        row = json.loads(json.dumps(capture(raw), allow_nan=False))
        self.assertEqual(row['status'], 'acl_decoded')
        self.assertEqual(base64.b64decode(row['raw_base64']), raw)
        self.assertEqual([t['state'] for t in row['acl']['tracks']], ['default', 'varying', 'default'])
        self.assertEqual(row['acl']['tracks'][1]['clip_range'], [1, 2, 3, 7, 7, 7])
        self.assertEqual(row['acl']['segments'][0]['bit_rate_codes'], [1])
        self.assertEqual(row['acl']['segments'][0]['pose_bits'], 9)
        self.assertEqual(len(base64.b64decode(row['acl']['segments'][0]['payload_base64'])), 3)

    def test_acl_dimension_mismatch_preserves_envelope(self):
        row = capture(wrapped(acl_fixture(True)))
        self.assertEqual(row['status'], 'envelope_decoded')
        self.assertIn('dimensions disagree', row['diagnostic'])
