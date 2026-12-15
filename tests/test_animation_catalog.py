import unittest
from types import SimpleNamespace as N
from unittest.mock import patch
from io_snowdrop.animation_catalog import classify,scan,filtered,target_key
from io_snowdrop.mmb24 import Bone
from io_snowdrop.browser_session import BrowserSession
from test_raw_anim import fixture
from test_anim_container import fixture as envelope

I=(1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.)
def bone(name,parent):
    return Bone(name,I,parent,65535)

class AnimationCatalogTests(unittest.TestCase):
    def test_direct_and_unsupported_codec(self):
        bs=[bone('a',-1),bone('b',0)]
        self.assertEqual(classify(fixture(),bs)['status'],'direct')
        self.assertEqual(classify(envelope(),bs)['status'],'unsupported')
        self.assertEqual(classify(b'bad',bs)['status'],'unsupported')

    def test_reference_projection(self):
        target=[bone('a',-1)]
        reference=[bone('a',-1),bone('b',0)]
        self.assertEqual(classify(fixture(),target)['status'],'reference_needed')
        self.assertEqual(classify(fixture(),target,reference)['status'],'reference')
        self.assertEqual(classify(fixture(),[bone('other',-1)],reference)['status'],'incompatible')

    def test_detached_hierarchy_not_ordinary_compatible(self):
        target=[N(name='a',parent=-1,matrix=I),N(name='b',parent=0,matrix=I),N(name='c',parent=1,matrix=I)]
        from io_snowdrop.anim_container import parse
        from dataclasses import replace
        clip=replace(parse(fixture()),names=('a','b','c'),parents=(-1,0,0))
        with patch('io_snowdrop.animation_catalog.parse',return_value=clip),patch('io_snowdrop.animation_catalog.open_clip',return_value=N()):
            self.assertEqual(classify(b'',target)['status'],'alternate')
        target[2].parent=-1
        with patch('io_snowdrop.animation_catalog.parse',return_value=clip),patch('io_snowdrop.animation_catalog.open_clip',return_value=N()):
            self.assertEqual(classify(b'',target)['status'],'incompatible')

    def test_budget_missing_parts_and_filtered_rows(self):
        bs=[bone('a',-1),bone('b',0)]
        raw=fixture()
        entries=[N(path=f'art/{name}.anim',chunks=[N(raw_size=len(raw))]) for name in ('a','b','c')]
        cat=N(search=lambda *args:(entries,False),parts={},inspect=lambda e:dict(status='missing parts' if e==entries[0] else 'ready'),read=lambda e:raw)
        result=scan(cat,'',bs,max_bytes=len(raw))
        self.assertEqual([r['status'] for r in result['rows']],['unavailable','direct','deferred'])
        self.assertTrue(result['truncated'])
        self.assertEqual(len(filtered(result,'ready')),1)
        self.assertEqual(len(filtered(result,'issues')),2)
        self.assertEqual(result['bytes'],len(raw))

    def test_cache_requires_exact_target_and_query(self):
        bs=[bone('a',-1),bone('b',0)]
        session=BrowserSession.__new__(BrowserSession)
        session._animation_scan=('a',target_key(bs),dict(rows=[dict(status='direct')]))
        self.assertIsNotNone(session.analyzed_animations('a',bs))
        self.assertIsNone(session.analyzed_animations('b',bs))
        self.assertIsNone(session.analyzed_animations('a',[bone('a',-1),bone('b',-1)]))
