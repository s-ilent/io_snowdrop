import json
import unittest

from io_snowdrop.jsontext import json_text


class JsonTextTests(unittest.TestCase):
    def test_exact_deserialization(self):
        payload = {
            'schema': 'snowdrop.test/1',
            'name': 'chr_\u00e9\u4e2d',
            'values': [0, -1, 1.5, -2.25, 1e-9, True, False, None],
            'nested': {'a': [{'b': 'c'}], 'd': 'e,f:g'},
            'records': [{'index': i, 'weights': [0.5, 0.25, 0.25]} for i in range(200)],
        }
        text = json_text(payload)
        self.assertEqual(json.loads(text), json.loads(json.dumps(payload)))
        self.assertIsInstance(text, str)

    def test_small_documents_stay_compact(self):
        self.assertEqual(json_text({}), '{}')
        self.assertEqual(json_text([]), '[]')
        self.assertEqual(json_text({'a': 1}), '{"a":1}')

    def test_lines_are_bounded(self):
        payload = [{'index': i, 'name': 'item-%d' % i, 'values': [i, i * 2, i * 3]} for i in range(5000)]
        width = 200
        text = json_text(payload, width=width)
        lines = text.splitlines()
        self.assertGreater(len(lines), 100)
        self.assertLessEqual(max(len(line) for line in lines), width + 64)
        # Bounded lines must not come at the cost of payload validity or content.
        self.assertEqual(json.loads(text), json.loads(json.dumps(payload)))

    def test_large_payload_has_no_pathological_line(self):
        payload = {'records': [{'path': 'steambot/baked/art/characters/chr_test/rig/chr_test.mmb',
                                'parts': [62, 237], 'weights': [0.25] * 8} for _ in range(20000)]}
        text = json_text(payload)
        self.assertGreater(len(text), 1000000)
        lines = text.splitlines()
        self.assertGreater(len(lines), 1000)
        self.assertLess(max(len(line) for line in lines), 2000)
        self.assertEqual(json.loads(text), json.loads(json.dumps(payload)))
