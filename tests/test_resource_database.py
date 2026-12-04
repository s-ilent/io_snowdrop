import tempfile
import unittest
from pathlib import Path
from io_snowdrop.resource_database import ResourceDatabase


class ResourceDatabaseTests(unittest.TestCase):
    def test_identity_dedup_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'resources.sqlite3'
            with ResourceDatabase(p,'toc-a') as db:
                a=db.put('art/a.unknown',b'data');b=db.put('art/b.unknown',b'data')
                self.assertEqual(a['document'],b['document'])
                self.assertEqual(db.stats()['blobs'],1)
                self.assertEqual(db.stats()['resources'],2)
                db.put('art/tex.dds',b'data',kind='dds_top')
                self.assertEqual(db.stats()['blobs'],1)
                self.assertEqual(db.document('art/tex.dds','dds_top')['status'],'derived_only')
                with self.assertRaises(ValueError):db.put('art/a.unknown',b'other')
                self.assertEqual(db.raw('art/a.unknown'),b'data')
                self.assertIsNone(db.document('art/a.unknown',options={'lod':1}))
            with ResourceDatabase(p,readonly=True) as db:
                self.assertEqual(db.raw('art/b.unknown'),b'data')
                self.assertEqual(db.dataset,'toc-a')
            with self.assertRaisesRegex(ValueError,'different TOC'):ResourceDatabase(p,'toc-b')

    def test_dependencies_and_placeholders(self):
        with tempfile.TemporaryDirectory() as tmp, ResourceDatabase(Path(tmp)/'a.db','test') as db:
            raw=b'include defs/a.fruit\nMetadata root\n{\n file art/Mesh.mphys\n}\n'
            db.record_plan({'rows':[{'path':'art/Mesh.mphys','match':'not indexed','status':'not indexed'},
                                    {'path':'art/mesh.mphys','match':'exact','status':'missing parts'}]})
            result=db.put('art/a.juice',raw)
            self.assertEqual(result['status'],'decoded')
            refs=db.outgoing('art/a.juice');self.assertEqual(len(refs),2)
            self.assertEqual(refs[1]['resolution']['status'],'casefold_candidate')
            self.assertEqual(db.incoming('art/mesh.mphys'),[])
            db.put('art/Mesh.mphys',b'unsupported')
            self.assertEqual(db.incoming('art/Mesh.mphys')[0]['source'],'art/a.juice')
            self.assertEqual(db.resolve('ART/MESH.MPHYS',allow_casefold=True)['status'],'ambiguous')
            self.assertEqual(db.document('art/Mesh.mphys')['status'],'raw_only')
            self.assertEqual(db.raw('art/a.juice'),raw)
            with self.assertRaises(ValueError):db.put('../escape',b'bad')

    def test_representations_and_decoder_failure(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, ResourceDatabase(Path(tmp)/'a.db','test') as db:
            db.put('art/a.dds',b'top',kind='dds_top');db.put('art/a.dds',b'full',kind='dds_full')
            self.assertEqual(len(db.representations('art/a.dds')),2)
            with self.assertRaises(KeyError):db.raw('art/a.dds')
            with patch('io_snowdrop.resource_database.decode_payload',side_effect=RuntimeError('reader failure')):
                self.assertEqual(db.put('art/a.foo',b'data')['status'],'decoder_error')
            self.assertEqual(db.raw('art/a.foo'),b'data')
            self.assertIsNone(db.document('art/a.foo'))
            self.assertEqual(db.put('art/a.foo',b'data')['status'],'raw_only')
