import base64
import hashlib
import json
import unittest
from io_snowdrop.juice import capture, parse, walk, JuiceError


class JuiceTests(unittest.TestCase):
    def test_nested_records_and_references(self):
        raw = (b'include "defs/some schema.fruit"\r\n\r\n'
               b'Metadata root < uid=0123456789abcdef0123456789abcdef >\r\n{\r\n'
               b'  entries\r\n  {\r\n    Item 0\r\n    {\r\n'
               b'      enabled TRUE\r\n      mask 1536\r\n      matrix 1.0;0.0;-2.0\r\n'
               b'      file art/some shape.mphys\r\n      material 00000000000000000000000000000000\r\n'
               b'      name "some name"\r\n      mask 1\r\n    }\r\n  }\r\n}\r\n')
        row = json.loads(json.dumps(capture(raw),allow_nan=False))
        self.assertEqual(row['status'],'decoded')
        self.assertEqual(base64.b64decode(row['raw_base64']),raw)
        self.assertEqual(row['sha256'],hashlib.sha256(raw).hexdigest())
        fields=[r for r in walk(row['statements']) if r['kind']=='field']
        self.assertEqual([r['value_kind'] for r in fields],['bool','int','numeric_sequence','text','uid_candidate','quoted_string','int'])
        self.assertEqual(fields[2]['value'],[1.,0.,-2.])
        self.assertEqual([r['value'] for r in fields if r['name']=='mask'],[1536,1])
        self.assertEqual([r['path'] for r in row['references']],['defs/some schema.fruit','art/some shape.mphys'])
        for r in walk(row['statements']):
            self.assertTrue(raw[r['offset']:r['offset']+r['size']].strip())
        self.assertEqual(row['statements'][1]['attributes_raw'].strip(),'uid=0123456789abcdef0123456789abcdef')

    def test_unsupported_preserved(self):
        for raw in (b'\xff',b'Thing x { value TRUE }',b'Thing x\n{\n',b'}\n',b'\xef\xbb\xbfX',b'include bad\n'):
            with self.subTest(raw=raw):
                row=capture(raw);self.assertEqual(row['status'],'raw_only')
                self.assertEqual(base64.b64decode(row['raw_base64']),raw)
                self.assertTrue(row['diagnostic'])

    def test_bounds(self):
        raw=b'Thing x\n{\n A 0\n {\n v 1\n }\n}\n'
        for limits in ({'max_bytes':1},{'max_depth':1},{'max_lines':2}):
            with self.subTest(limits=limits),self.assertRaises(JuiceError):parse(raw,**limits)

    def test_empty_and_unquoted_spaces(self):
        rows=parse(b'include defs/a schema.fruit\nThing x\n{\n}\n')
        self.assertEqual(rows[0]['path'],'defs/a schema.fruit')
        self.assertEqual(rows[1]['children'],[])
