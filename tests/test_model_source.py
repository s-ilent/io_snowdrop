import base64
import hashlib
import json
import unittest
from dataclasses import dataclass
from io_snowdrop.model_source import snapshot
import struct


@dataclass
class Bone:
    name: str
    matrix: tuple
    parent: int
    auxiliary_index: int


@dataclass
class Mesh:
    name: str
    metadata: dict
    positions: list


class ModelSourceTests(unittest.TestCase):
    def test_selected_ranges_and_unmapped(self):
        raw = b'MMB\x18' + bytes(range(96))
        p0 = (3, 3, 0, 0, 0, 0, 20, 10, 0)
        p1 = (3, 3, 0, 0, 0, 0, 30, 10, 0)
        q1 = (0, 40, 8, 0, 48, 12)
        attrs = {(0, 0): (11, 0, 0, struct.Struct('<4h'))}
        h = dict(name='face', lods=[(p0, q1), (p1, q1)], gpu=True,
                 attrs=attrs, source=attrs, palette=(), lodmap=1)
        other = dict(h, name='face', gpu=False, lods=[(p0, None)])
        mesh = Mesh('face', {'lod': 1}, [(1, 2, 3)])
        b = Bone('root', (1,), -1, 0)
        result = json.loads(json.dumps(snapshot(raw, [b], b'aux', [h, other],
                          [1, None], [mesh], lod=0, lod_mode='logical'), allow_nan=False))
        self.assertEqual(result['sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(base64.b64decode(result['pregeometry']['base64']), raw[:20])
        self.assertEqual(base64.b64decode(result['auxiliary_base64']), b'aux')
        self.assertEqual(result['bones'][0]['auxiliary_index'], 0)
        a, z = result['sections']
        self.assertEqual(a['section_index'], 0)
        self.assertEqual(a['physical_lod'], 1)
        self.assertEqual(a['mesh']['positions'], [[1, 2, 3]])
        self.assertEqual(a['primary_descriptors'][0]['encoding'], '<4h')
        self.assertEqual([x['offset'] for x in a['stored_spans']], [30, 40, 48])
        for s in a['stored_spans']:
            self.assertEqual(base64.b64decode(s['base64']), raw[s['offset']:s['offset']+s['size']])
        self.assertEqual(z['section_index'], 1)
        self.assertEqual(z['status'], 'unmapped')
        self.assertNotIn('stored_spans', z)
        self.assertNotIn('mesh', z)

    def test_section_count_mismatch(self):
        with self.assertRaises(ValueError):
            snapshot(b'MMB\x18', [], b'', [{}], [], [], lod=0, lod_mode='physical')


class DecodeSourceTests(unittest.TestCase):
    def test_decode_is_unchanged(self):
        from io_snowdrop.mmb24 import decode
        from test_import import fixture
        for gpu in (True, False):
            with self.subTest(gpu=gpu):
                raw = fixture(gpu)
                source = {}
                self.assertEqual(decode(raw, source=source), decode(raw))
                row = source['sections'][0]
                self.assertEqual(row['mesh']['triangles'], [(0, 1, 2)])
                self.assertEqual(len(row['stored_spans']), 3 if gpu else 1)
                json.dumps(source, allow_nan=False)

    def test_only_selected_lod_and_unmapped(self):
        from io_snowdrop.mmb24 import decode, headers
        from test_lod_header import plain_lods
        raw = plain_lods(2, 0x11111100)
        _, _, h = headers(raw)
        source = {}
        decode(raw, 7, lod_mode='logical', source=source)
        self.assertEqual([s['offset'] for s in source['sections'][0]['stored_spans']],
                         [h[0]['lods'][1][0][6]])
        source = {}
        decode(plain_lods(), 7, lod_mode='logical', source=source)
        self.assertEqual(source['sections'][0]['status'], 'unmapped')
        self.assertNotIn('mesh', source['sections'][0])
