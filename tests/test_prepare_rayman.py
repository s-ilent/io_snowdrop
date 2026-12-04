import unittest
from types import SimpleNamespace
from prepare_rayman import TARGETS, select
from snowdrop_extract import ExtractError

class PrepareTests(unittest.TestCase):
    def test_select(self):
        rows=[SimpleNamespace(path=x) for x in TARGETS]
        self.assertEqual(list(select(rows+[SimpleNamespace(path='unrelated')]).values()),rows)
    def test_duplicate(self):
        rows=[SimpleNamespace(path=x) for x in TARGETS]
        with self.assertRaises(ExtractError):select(rows+rows[:1])
    def test_missing(self):
        with self.assertRaises(ExtractError):select([SimpleNamespace(path=x) for x in TARGETS[:-1]])
