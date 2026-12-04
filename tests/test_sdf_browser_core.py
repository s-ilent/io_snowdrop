import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from snowdrop_archive import Chunk, Entry
from sdf_browser_core import Catalog, Decoder, pack_entry, unpack_entry


class BrowserTests(unittest.TestCase):
    def test_index_plan_and_extract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'sdf-A-0000.sdfdata').write_bytes(b'modelhair')
            def entry(path,offset,size,part=0):
                return Entry(path,1,0,0,(Chunk(size,size,offset,part,0,None,0,()),),())
            entries=[entry('art/chr_test/rig/chr_test_rig.mmb',0,5),
                     entry('art/chr_test/rig/chr_test_hair.mmb',5,4),
                     entry('art/chr_test/rig/chr_test_missing.mmb',0,1,99),
                     entry('art/other/other.mmb',0,5)]
            c=Catalog.__new__(Catalog);c.root=root;c.toc=root/'sdf.sdftoc';c.parts={};c.decoder=Decoder()
            c.db=sqlite3.connect(':memory:');c.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            for e in entries:c.db.execute('INSERT INTO files VALUES(?,?,?,?)',(e.path,e.path.casefold(),'.mmb',pack_entry(e)))
            self.assertEqual(unpack_entry(entries[0].path,pack_entry(entries[0])),entries[0])
            self.assertEqual(c.resolve(entries[0].path.upper())[1],'casefold')
            self.assertEqual(len(c.search('chr_test')[0]),3)
            plan=c.plan([entries[0].path]);rows={r['path']:r for r in plan['rows']}
            self.assertEqual(len(rows),3);self.assertEqual(rows[entries[2].path]['missing_parts'],[99])
            self.assertEqual(rows[entries[1].path]['status'],'ready')
            chosen=[r['path'] for r in rows.values() if r['status']=='ready']
            manifest,path=c.extract(plan,chosen,root/'out')
            self.assertEqual(json.loads(path.read_text())['schema'],'snowdrop.extraction/1')
            self.assertEqual((root/'out'/entries[0].path).read_bytes(),b'model')
            self.assertEqual((root/'out'/entries[1].path).read_bytes(),b'hair')
            self.assertEqual(sum(r['result']=='extracted' for r in manifest['files']),2)
            second,_=c.extract(plan,chosen,root/'out')
            self.assertEqual(sum(r['result']=='already present' for r in second['files']),2)
            self.assertEqual((root/'out'/entries[0].path).read_bytes(),b'model')
            c.close()
