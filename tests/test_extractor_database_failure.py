import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from snowdrop_archive import Chunk, Entry
from sdf_browser_core import Catalog, pack_entry
from io_snowdrop.resource_database import ResourceDatabase


class DatabaseFailureTests(unittest.TestCase):
    def test_catalog_temp_store_memory(self):
        with patch('sdf_browser_core.read_table',return_value=({},b'')), patch('sdf_browser_core.entries',return_value=iter(())), patch('sdf_browser_core.textures.header_records',return_value=[]):
            c=Catalog('fixture.sdftoc')
            try:self.assertEqual(c.db.execute('PRAGMA temp_store').fetchone()[0],2)
            finally:c.close()

    def test_database_open_error_reports_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'missing'/'resources.db'
            with self.assertRaisesRegex(sqlite3.OperationalError,'resources.db'):
                ResourceDatabase(path,'test')

    def test_database_failure_does_not_block_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);toc=root/'sdf.sdftoc';toc.write_bytes(b'test toc')
            (root/'sdf-A-0000.sdfdata').write_bytes(b'model')
            e=Entry('art/test.mmb',1,0,0,(Chunk(5,5,0,0,0,None,0,()),),())
            c=Catalog.__new__(Catalog);c.root=root;c.toc=toc;c.parts={};c.decoder=None
            c.db=sqlite3.connect(':memory:');c.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            c.db.execute('INSERT INTO files VALUES(?,?,?,?)',(e.path,e.path,'.mmb',pack_entry(e)))
            try:
                plan=c.plan([e.path],related=False)
                out=root/'out';out.mkdir();blocked=out/'snowdrop-resources.sqlite3';blocked.mkdir()
                manifest,path=c.extract(plan,[e.path],out,database=True)
                self.assertIn(str(blocked),manifest['database_error'])
                self.assertNotIn('resource_database',manifest)
                self.assertEqual(manifest['files'][0]['result'],'extracted')
                self.assertEqual((out/e.path).read_bytes(),b'model')
                self.assertTrue(blocked.is_dir())
                self.assertTrue(path.is_file())
            finally:c.close()
