import sqlite3
import unittest
from unittest.mock import patch
from sdf_browser_core import Catalog


class BrowseSearchTests(unittest.TestCase):
    def test_named_filter_terms_and_paging(self):
        c=Catalog.__new__(Catalog)
        c.db=sqlite3.connect(':memory:')
        try:
            c.db.execute('CREATE TABLE files(path TEXT, folded TEXT, ext TEXT, payload TEXT)')
            paths=['art/chr_barbara_01/rig/hair.mmb','art/chr_barbara_02/rig/hair.mmb',
                   'maps/id/barbara_hair.mmb','game/maps/id/barbara_hair.mmb','art/chr_barbara_01/hair.dds']
            c.db.executemany('INSERT INTO files VALUES(?,?,?,?)',[(p,p,p[-4:],'[]') for p in paths])
            with patch('sdf_browser_core.unpack_entry',side_effect=lambda path,payload:path):
                self.assertEqual(c.search('Hair Barbara',named_only=True,limit=1),([paths[0]],True))
                self.assertEqual(c.search('Hair Barbara',named_only=True,limit=1,offset=1),([paths[1]],False))
                self.assertEqual(len(c.search('Hair Barbara')[0]),4)
                self.assertEqual(c.characters('Barbara')[1],2)
        finally:c.close()
