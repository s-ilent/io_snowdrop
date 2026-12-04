import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from io_snowdrop.source_documents import SourceDocuments
from io_snowdrop.preview_profile import load_profile,preview_material,alternate_labels,categories
from io_snowdrop.native_materials import facial_mapping,FIELDS
from test_bv2 import fixture


class SourceDocumentsTests(unittest.TestCase):
    def test_raw_records_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'graph';p.write_bytes(fixture([('key',1)],[(92,[1,2,3,4]),(0,[1,0,15])]))
            src=SourceDocuments();doc=src.read('visuals',p)
            self.assertIs(src.read('visuals',p),doc)
            self.assertIsNone(src.read('missing',p.with_suffix('.absent')))
            q=p.with_suffix('.bad');q.write_bytes(b'bad');self.assertIsNone(src.read('bad',q))
            data=json.loads(json.dumps(src.snapshot(),allow_nan=False))['documents']
            self.assertEqual(data['visuals']['records'],[{'index':3,'tag':92,'words':[1,2,3,4]},{'index':4,'tag':0,'words':[1,0,15]}])
            self.assertEqual(data['visuals']['root_word'],19)
            self.assertEqual(data['missing']['status'],'missing');self.assertEqual(data['bad']['status'],'unsupported')

    def test_profile_generic_and_legacy(self):
        p=load_profile();self.assertEqual(preview_material(p,'chr_rayman_01','msh_head')['base_color'],'raymanbody_d.dds')
        self.assertEqual(preview_material({},'chr_rayman_01','msh_head'),{})
        self.assertEqual(preview_material(p,'other','msh_head'),{})
        names=['root','def_facePanel_L_0','def_L_index_0'];bones=[N(name=n,parent=-1 if i==0 else 0) for i,n in enumerate(names)]
        self.assertEqual(categories(bones,p),['Body','Technical','Fingers']);self.assertEqual(categories(bones,{}),['Body']*3)
        a,b=[N(path=Path('chr_rayman_01_rig.mmb'),mesh=N(name=n)) for n in ('msh_hair','msh_helico')]
        self.assertEqual(alternate_labels([a,b],p),{id(b):'Helicopter mode'});self.assertEqual(alternate_labels([a,b],{}),{})
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'profile.json';f.write_text(json.dumps({'schema':1,'rules':[{'model_contains':'other','materials':{'face':{'base_color':'new.dds'}}}]}))
            self.assertEqual(preview_material(load_profile(f),'other','face'),{'base_color':'new.dds'})

    def test_facial_without_material(self):
        a=N(name='face',metadata={'lod':0},**{k:[] for k in FIELDS});b=N(**vars(a));d=N(**vars(a));d.positions=[(1,2,3)]
        decoded=[(Path(p),[],b'', [m]) for p,m in zip(('a.mmb','b.mmb','d.mmb'),(a,b,d))]
        r=dict(model='art/a.mmb',mesh='face',shape='smile',source=0.)
        out=facial_mapping(decoded,[r],{})
        self.assertEqual(out['a:face'],out['b:face']);self.assertEqual(out['a:face']['source_facial_bindings'],[r]);self.assertNotIn('d:face',out)
