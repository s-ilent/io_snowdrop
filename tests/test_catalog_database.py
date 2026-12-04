import sqlite3
import tempfile
import unittest
from pathlib import Path
from snowdrop_archive import Chunk, Entry
from sdf_browser_core import Catalog, Decoder, pack_entry
from io_snowdrop.resource_database import ResourceDatabase


class CatalogDatabaseTests(unittest.TestCase):
    def test_extract_to_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=b'include defs/schema.fruit\nMetadata root\n{\n enabled TRUE\n}\n'
            (root/'sdf-A-0000.sdfdata').write_bytes(raw);toc=root/'sdf.sdftoc';toc.write_bytes(b'fixture toc')
            e=Entry('art/test.juice',1,0,0,(Chunk(len(raw),len(raw),0,0,0,None,0,()),),())
            c=Catalog.__new__(Catalog);c.root=root;c.toc=toc;c.parts={};c.decoder=Decoder()
            c.db=sqlite3.connect(':memory:');c.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            c.db.execute('INSERT INTO files VALUES(?,?,?,?)',(e.path,e.path,'.juice',pack_entry(e)))
            plan=c.plan([e.path]);chosen=[e.path]
            # Existing loose files must also be eligible for database ingestion.
            first,_=c.extract(plan,chosen,root/'out')
            self.assertEqual(first['files'][0]['result'],'extracted')
            manifest,_=c.extract(plan,chosen,root/'out',database=True)
            self.assertEqual(manifest['files'][0]['result'],'already present')
            self.assertEqual(manifest['files'][0]['database']['status'],'decoded')
            with ResourceDatabase(root/'out'/manifest['resource_database'],readonly=True) as db:
                self.assertEqual(db.raw(e.path),raw)
                self.assertEqual(db.outgoing(e.path)[0]['path'],'defs/schema.fruit')
                self.assertEqual(db.stats()['plans'],1)
                self.assertEqual(db.stats()['resources'],2)
            c.close()
