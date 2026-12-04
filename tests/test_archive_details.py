import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from snowdrop_archive import Chunk, Entry
from sdf_browser_core import Catalog


class ArchiveDetailsTests(unittest.TestCase):
    def test_all_parts_and_required_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=Catalog.__new__(Catalog);c.root=Path(tmp);c.parts={}
            (c.root/'sdf-A-0014.sdfdata').write_bytes(b'abcd')
            chunks=(Chunk(4,4,0,14,0,None,0,()),Chunk(8,8,2,22,0,None,0,()))
            e=Entry('art/a.mmb',1,0,0,chunks,())
            row=c.inspect(e)
            self.assertEqual(row['parts'],[14,22]);self.assertEqual(row['all_parts'],[14,22])
            self.assertEqual(row['missing_parts'],[22]);self.assertEqual(row['status'],'missing parts')
            self.assertEqual(row['chunks'][1]['archive'],'sdf-A-0022.sdfdata')
            self.assertEqual(row['chunks'][1]['offset'],2)
            with patch.object(c,'requirements',return_value=((chunks[0],),None)):
                row=c.inspect(e)
                self.assertEqual(row['status'],'ready');self.assertEqual(row['parts'],[14])
                self.assertEqual(row['all_parts'],[14,22]);self.assertFalse(row['chunks'][1]['required'])
            with patch.object(c,'requirements',side_effect=ValueError('unsupported layout')):
                row=c.inspect(e)
                self.assertEqual(row['status'],'unsupported');self.assertEqual(row['all_parts'],[14,22])
                self.assertIsNone(row['chunks'][0]['required']);self.assertEqual(len(row['chunks']),2)
