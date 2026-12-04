import sqlite3
import tempfile
import unittest
from pathlib import Path
from snowdrop_archive import Chunk, Entry
from sdf_browser_core import Catalog, Decoder, pack_entry


class ExistingOutputTests(unittest.TestCase):
    def test_repeat_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);raw=b'model';(root/'sdf-A-0000.sdfdata').write_bytes(raw)
            e=Entry('art/test.mmb',1,0,0,(Chunk(len(raw),len(raw),0,0,0,None,0,()),),())
            c=Catalog.__new__(Catalog);c.root=root;c.toc=root/'sdf.sdftoc';c.parts={};c.decoder=Decoder()
            c.db=sqlite3.connect(':memory:');c.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            c.db.execute('INSERT INTO files VALUES(?,?,?,?)',(e.path,e.path,'.mmb',pack_entry(e)))
            try:
                plan=c.plan([e.path],related=False);out=root/'out';dst=out/e.path
                first,_=c.extract(plan,[e.path],out)
                self.assertEqual(first['files'][0]['result'],'extracted')
                stamp=dst.stat().st_mtime_ns
                second,_=c.extract(plan,[e.path],out)
                self.assertEqual(second['files'][0]['result'],'already present')
                self.assertEqual(second['files'][0]['sha256'],first['files'][0]['sha256'])
                self.assertEqual(dst.stat().st_mtime_ns,stamp)
                for different in (b'other',b'mode',b'modelx'):
                    dst.write_bytes(different)
                    conflict,_=c.extract(plan,[e.path],out)
                    self.assertEqual(conflict['files'][0]['result'],'failed')
                    self.assertIn('kept unchanged',conflict['files'][0]['error'])
                    self.assertEqual(dst.read_bytes(),different)
            finally:c.close()
