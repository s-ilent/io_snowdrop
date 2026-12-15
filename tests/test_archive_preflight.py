import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from io_snowdrop.snowdrop_archive import Chunk, Entry
from io_snowdrop.snowdrop_extract import probe_chunk, ExtractError
from io_snowdrop.sdf_browser_core import Catalog

MAGIC=bytes.fromhex('28b52ffd')


class ArchivePreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.catalog=Catalog.__new__(Catalog)
        self.catalog.root=Path(self.tmp.name)
        self.catalog.parts={}
        self.path=self.catalog.root/'sdf-A-0233.sdfdata'

    def inspect(self,*chunks):
        return self.catalog.inspect(Entry('art/test.mmb',1,0,0,tuple(chunks),()))

    def test_raw_pages_have_no_frame_header(self):
        # Zero stored page size denotes a raw page; an explicit raw-sized
        # page also bypasses the compressed-frame check.
        raw=b'R'*65536
        self.path.write_bytes(raw+raw+b'Z'*5)
        c=Chunk(131077,131077,0,233,0,19,0,(0,65536,0))
        self.assertEqual(self.inspect(c)['status'],'ready')

    def test_unpaged_codec19_requires_frame(self):
        self.path.write_bytes(b'not a frame')
        c=Chunk(256,11,0,233,0,19,0,())
        row=self.inspect(c)
        self.assertEqual(row['status'],'archive mismatch')
        self.assertEqual(row['mismatched_parts'],[233])
        self.assertEqual(row['missing_parts'],[])
        self.assertEqual(row['chunks'][0]['preflight'],'failed')

    def test_first_magic_does_not_admit_wrong_page_layout(self):
        self.path.write_bytes(MAGIC+b'abcd'+b'bad!' +MAGIC+b'ijkl')
        c=Chunk(3*65536,20,0,233,0,19,0,(8,4,8))
        row=self.inspect(c)
        self.assertEqual(row['status'],'archive mismatch')
        self.assertIn('offset 8 (page 1)',row['diagnostic'])

    def test_mixed_paged_valid_boundaries(self):
        self.path.write_bytes(MAGIC+b'abcd'+b'R'*65536+MAGIC+b'efgh')
        c=Chunk(3*65536,65552,0,233,0,19,0,(8,0,8))
        row=self.inspect(c)
        self.assertEqual(row['status'],'ready')
        self.assertEqual(row['chunks'][0]['preflight'],'sampled')

    def test_sampled_is_not_payload_validation(self):
        self.path.write_bytes(MAGIC)
        c=Chunk(128,4,0,233,0,19,0,())
        self.assertEqual(self.inspect(c)['status'],'ready')
        # A magic-only sample is insufficient to decode a frame. The
        # existing strict extractor remains the final admission gate.

    def test_invalid_indexed_sizes(self):
        self.path.write_bytes(MAGIC+b'abcd')
        c=Chunk(2*65536,8,0,233,0,19,0,(8,))
        with self.assertRaisesRegex(ExtractError,'do not cover chunk'):
            probe_chunk(self.path,c)

    def test_nonrequired_texture_chunk_is_not_probed(self):
        self.path.write_bytes(b'raw!'+b'bad!')
        chunks=(Chunk(4,4,0,233,0,None,0,()),Chunk(128,4,4,233,0,19,0,()))
        with patch.object(self.catalog,'requirements',return_value=((chunks[0],),None)):
            row=self.inspect(*chunks)
        self.assertEqual(row['status'],'ready')
        self.assertEqual(row['chunks'][1]['preflight'],'not checked')

    def test_missing_and_mismatched_parts_both_reported(self):
        self.path.write_bytes(b'bad!')
        chunks=(Chunk(128,4,0,233,0,19,0,()),Chunk(4,4,0,234,0,None,0,()))
        row=self.inspect(*chunks)
        self.assertEqual(row['status'],'archive mismatch')
        self.assertEqual(row['missing_parts'],[234])
        self.assertEqual(row['mismatched_parts'],[233])


if __name__=='__main__':unittest.main()
