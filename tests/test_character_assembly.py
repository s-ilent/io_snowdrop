import unittest
from types import SimpleNamespace as N
from unittest.mock import patch
from io_snowdrop.character_assembly import inspect_targets,candidates_for,default_choice,checked_for_choice,material_graph_scope
from io_snowdrop.browser_session import BrowserSession
from test_native_bindings import g,t,c
from io_snowdrop.mmb24 import FormatError

ROOT='art/chr_test'
BODY=ROOT+'/rig/chr_test_rig_realtime.mmb'
HAIR=BODY.replace('.mmb','_hair.mmb')
SHOP=BODY.replace('_rig','_costumeshop_rig')
SHOPHAIR=SHOP.replace('.mmb','_hair.mmb')
HAT=ROOT+'/rig/hat.mmb'
FACE=ROOT+'/rig/face.mmb'
OTHER='art/chr_other/rig/chr_other_rig.mmb'
V='graphs/test.mcompoundnode'
S='graphs/shop.mgraphobject'
W='graphs/other.mcompoundnode'
GEAR='graphs/hat.mgraphobject'
TEX='art/texture.dds'

def mesh(model,**kw):
    return t(type='prefab:MeshSkinned',ModelFile=model,MeshName='body',**kw)

def targets(*models):
    return inspect_targets(g({i:mesh(m) for i,m in enumerate(models)},[]))

def plan(graphs,missing=(),extra=()):
    models={t['model'] for ts in graphs.values() for t in ts}
    paths=sorted(set(graphs)|models|{TEX}|set(extra))
    return {'rows':[dict(path=p,requested=[p],status='missing parts' if p in missing else 'ready') for p in paths],
            'assembly_graphs':graphs,'reference_edges':{p:[TEX,*[r['model'] for r in ts]] for p,ts in graphs.items()},'diagnostics':[]}

class AssemblyTests(unittest.TestCase):
    def test_actual_nested_targets_not_dictionary_or_blendshape(self):
        root=g({1:mesh(BODY),2:t(type='prefab:BlendShapes',ModelFile=OTHER,MeshName='x'),
                3:c(OTHER,'string'),4:t(type='internal:Group',graph=g({5:mesh(HAIR),6:c(1,'integer')},[(6,0,5,1)]))},[])
        rows=inspect_targets(root)
        self.assertEqual([r['model'] for r in rows],[BODY,HAIR])
        self.assertEqual(rows[1]['graph'],[4])
        self.assertEqual(rows[1]['incoming'][0]['target_pin'],1)

    def test_main_and_shop_are_separate(self):
        p=plan({V:targets(BODY,HAIR),S:targets(SHOP,SHOPHAIR)})
        choices=candidates_for(p,group=[BODY,HAIR,SHOP,SHOPHAIR])
        self.assertEqual(len(choices),2)
        choice=default_choice(choices,[BODY,HAIR],group=[BODY,HAIR,SHOP,SHOPHAIR])
        self.assertEqual(choice['models'],[BODY,HAIR])
        checked=checked_for_choice(p,choice)
        self.assertIn(V,checked);self.assertIn(TEX,checked)
        self.assertNotIn(S,checked);self.assertNotIn(SHOP,checked)

    def test_incomplete_shop_not_partially_selected(self):
        p=plan({S:targets(SHOP,SHOPHAIR)},missing=[SHOPHAIR])
        choices=candidates_for(p,gears=[S])
        self.assertIsNone(default_choice(choices,costume=True))
        with self.assertRaisesRegex(ValueError,'incomplete'):checked_for_choice(p,choices[0])

    def test_missing_gear_collection_not_partial(self):
        p=plan({S:targets(SHOP,SHOPHAIR)},extra=[GEAR])
        self.assertEqual(candidates_for(p,gears=[S,GEAR]),[])

    def test_costume_gear_membership_not_unrelated_dependency(self):
        p=plan({S:targets(SHOP,SHOPHAIR),GEAR:targets(HAT),W:targets(OTHER)})
        choice=candidates_for(p,gears=[S,GEAR])[0]
        self.assertEqual(choice['models'],[SHOP,SHOPHAIR,HAT])
        self.assertTrue(choice['review_required'])
        self.assertNotIn(OTHER,checked_for_choice(p,choice))
        self.assertIsNone(default_choice([choice],costume=True))

    def test_independent_visuals_never_merged(self):
        p=plan({V:targets(BODY),S:targets(HAT),W:targets(FACE)})
        cs=candidates_for(p,group=[BODY,HAT,FACE])
        self.assertEqual(len(cs),3)
        self.assertIsNone(default_choice(cs,group=[BODY,HAT,FACE]))
        self.assertTrue(all(len(c['models'])==1 for c in cs))

    def test_same_models_different_graphs_ambiguous(self):
        p=plan({V:targets(BODY,HAIR),W:targets(BODY,HAIR)})
        cs=candidates_for(p,group=[BODY,HAIR])
        self.assertIsNone(default_choice(cs,[BODY,HAIR],group=[BODY,HAIR]))

    def test_cross_group_reference_requires_review(self):
        p=plan({V:targets(BODY,OTHER)})
        cs=candidates_for(p,group=[BODY])
        self.assertTrue(cs[0]['review_required'])
        self.assertIsNone(default_choice(cs,[BODY],group=[BODY]))

    def test_explicit_visibility_field_requires_review(self):
        ts=inspect_targets(g({1:mesh(BODY,Visible=0),2:mesh(HAIR)},[]))
        cs=candidates_for(plan({V:ts}),group=[BODY,HAIR])
        self.assertIsNone(default_choice(cs,[BODY,HAIR],group=[BODY,HAIR]))

    def test_canonical_resource_identity(self):
        p=plan({V:targets(BODY.upper(),HAIR)})
        for row in p['rows']:
            if row['path']==BODY.upper():row.update(path=BODY,requested=[BODY.upper()])
        cs=candidates_for(p,group=[BODY,HAIR])
        self.assertEqual(cs[0]['models'],[BODY,HAIR])

class ReviewTests(unittest.TestCase):
    def session(self,p):
        session=BrowserSession.__new__(BrowserSession)
        session.catalog=N(plan=lambda *a,**kw:p)
        return session

    def test_no_conventional_main_still_lists_choices(self):
        p=plan({V:targets(FACE),S:targets(HAT)})
        row=dict(kind='character',root=ROOT,paths=(FACE,HAT),path=ROOT)
        result=self.session(p).review(row)
        self.assertEqual(len(result['assembly_candidates']),2)
        self.assertFalse(set(result['default_checked'])&{FACE,HAT})

    def test_model_group_default_scope(self):
        p=plan({V:targets(BODY,HAIR),S:targets(SHOP,SHOPHAIR)})
        row=dict(kind='character',root=ROOT,paths=(BODY,HAIR,SHOP,SHOPHAIR),path=ROOT)
        result=self.session(p).review(row)
        self.assertEqual(result['preferred_models'],[BODY,HAIR])
        self.assertIn(V,result['default_checked'])
        self.assertNotIn(S,result['default_checked'])

    def test_costume_shop_two_part_auto(self):
        p=plan({S:targets(SHOP,SHOPHAIR)})
        row=dict(kind='costume',path='art/costume.fruit',main_gears=[V],shop_gears=[S])
        result=self.session(p).review(row,shop=True)
        self.assertEqual(result['preferred_models'],[SHOP,SHOPHAIR])
        self.assertIn(S,result['default_checked'])

    def test_raw_override_remains_single_model(self):
        p=plan({V:targets(BODY,HAIR)},extra=[SHOP])
        row=dict(kind='character',root=ROOT,paths=(BODY,HAIR,SHOP),path=ROOT)
        result=self.session(p).review(row,variant=SHOP)
        self.assertEqual(result['preferred_models'],[SHOP])
        self.assertEqual(result['assembly_candidates'],[])

class DependencyScopeTests(unittest.TestCase):
    def test_selected_dependency_closure_and_material_scope(self):
        other_tex='art/shop.dds';nested='art/child.mcompoundnode';shader='art/test.mshadergraph'
        p=plan({V:targets(BODY,HAIR),S:targets(SHOP,SHOPHAIR)},extra=[other_tex,nested,shader])
        p['reference_edges'][V]+=[nested,SHOP]
        p['reference_edges'][nested]=[V,shader]
        p['reference_edges'][S]=[other_tex,SHOP,SHOPHAIR]
        p['assembly_candidates']=candidates_for(p,group=[BODY,HAIR,SHOP,SHOPHAIR])
        choice=default_choice(p['assembly_candidates'],[BODY,HAIR],group=[BODY,HAIR,SHOP,SHOPHAIR])
        checked=checked_for_choice(p,choice)
        self.assertEqual(set(checked),{BODY,HAIR,V,TEX,nested,shader})
        self.assertEqual(material_graph_scope(p,checked,choice['id']),[V])
        self.assertEqual(material_graph_scope(p,checked+[S],choice['id']),sorted([V,S]))

    def test_unavailable_alternative_does_not_disambiguate(self):
        p=plan({V:targets(BODY),S:targets(HAT)},missing=[HAT])
        cs=candidates_for(p,group=[BODY,HAT])
        self.assertIsNone(default_choice(cs,group=[BODY,HAT]))

    def test_empty_decoded_gear_not_proof_of_complete_costume(self):
        p=plan({V:targets(BODY),GEAR:[]})
        self.assertEqual(candidates_for(p,gears=[V,GEAR]),[])

    def test_duplicate_graph_conflict_clears_default_models(self):
        p=plan({V:targets(BODY,HAIR),W:targets(BODY,HAIR)})
        row=dict(kind='character',root=ROOT,paths=(BODY,HAIR),path=ROOT)
        result=ReviewTests().session(p).review(row)
        self.assertFalse(set(result['default_checked'])&{BODY,HAIR})
        self.assertEqual(result['default_assembly'],-1)

class SourceContextTests(unittest.TestCase):
    def test_model_identities_find_component_and_folder_aliases(self):
        from io_snowdrop.character_assembly import model_identities
        self.assertEqual(model_identities([
            'art/chr_seabreather_01/rig/chr_seabreather_body_01_rig_realtime.mmb',
            'art/chr_grand_minimus_06/rig/chr_her_grandminimus_06_costumeshop_rig.mmb']),
            ['grandminimus_06','seabreather_body_01'])

    def test_main_visuals_preferred_over_other_context(self):
        clothes=BODY.replace('.mmb','_clothes.mmb')
        visuals='graphs/chr_test_visuals.mcompoundnode'
        p=plan({visuals:targets(BODY,HAIR),W:targets(BODY,HAIR,clothes)})
        group=[BODY,HAIR,clothes]
        cs=candidates_for(p,group=group,root=ROOT)
        choice=default_choice(cs,group,group=group)
        self.assertEqual(choice['graphs'],[visuals])
        self.assertEqual(choice['core_models'],[BODY,HAIR])

    def test_optional_prop_proven_by_named_source_operator(self):
        ts=inspect_targets(g({1:mesh(BODY),2:mesh(HAIR),3:mesh(HAT),
                              4:t(type='internal:Compound',name='character_prop_visibility_by_skeleton')},
                             [(4,16283,3,0)]))
        p=plan({V:ts},missing=[HAT])
        cs=candidates_for(p,group=[BODY,HAIR,HAT])
        choice=default_choice(cs,[BODY,HAIR],group=[BODY,HAIR,HAT])
        self.assertEqual(choice['optional_models'],[HAT])
        self.assertEqual(choice['missing_models'],[])
        self.assertNotIn(HAT,checked_for_choice(p,choice))

    def test_prop_with_additional_unconditional_target_not_excluded(self):
        ts=inspect_targets(g({1:mesh(BODY),2:mesh(HAT),3:mesh(HAT),
                              4:t(type='internal:Compound',name='character_prop_visibility_by_skeleton')},
                             [(4,16283,2,0)]))
        p=plan({V:ts})
        choice=candidates_for(p,group=[BODY,HAT])[0]
        self.assertEqual(choice['optional_models'],[])
        self.assertTrue(choice['review_required'])

def encode_graph_fixture(root):
    """Minimal postorder BV2 writer for synthetic tables and records only."""
    from io_snowdrop.bv2 import Table,Record,Special
    from test_dependencies import word
    strings=[];records=[]
    def atom(value):
        if isinstance(value,str):
            if value not in strings:strings.append(value)
            return strings.index(value)*8+2
        if isinstance(value,int):return value*4
        if isinstance(value,Special):return value.index*4+3
        if isinstance(value,Record):
            records.append((value.tag,list(value.words)))
            return (len(records)+2)*4+3
        if isinstance(value,Table):
            words=[len(value.array),len(value.pairs)]
            words.extend(atom(v) for v in value.array)
            words.extend(atom(k) for k,v in value.pairs)
            words.extend(atom(v) for k,v in value.pairs)
            records.append((0,words))
            return (len(records)+2)*4+3
        raise TypeError(type(value))
    root_word=atom(root)
    words=[w for _,record in records for w in record]
    return (b'\xffBV2\x10'+b''.join(word(v) for v in
             (len(strings),len(records),sum(bool(tag&4) for tag,_ in records),len(words),root_word))
            +b''.join(word(len(s.encode())*2) for s in strings)
            +b''.join(s.encode()+b'\0' for s in strings)
            +b''.join(word(w) for w in words)+bytes(tag for tag,_ in records))


class ArchiveIntegrationTests(unittest.TestCase):
    def test_real_archive_plan_and_extraction_with_component_aliases(self):
        import sqlite3,tempfile
        from pathlib import Path
        from io_snowdrop.sdf_browser_core import Catalog,Decoder,pack_entry
        from io_snowdrop.snowdrop_archive import Chunk,Entry
        from io_snowdrop.bv2 import decode
        from test_import import fixture
        root='art/chr_seabreather_01'
        a=root+'/rig/chr_seabreather_body_01_rig_realtime.mmb'
        b=root+'/rig/chr_seabreather_head_01_rig_realtime.mmb'
        ga='graphs/chr_seabreather_body_01_visuals.mcompoundnode'
        gb='graphs/chr_seabreather_head_01_visuals.mcompoundnode'
        sa='art/a.mshader';sb='art/b.mshader'
        sources={a:fixture(),b:fixture(False),
                 ga:encode_graph_fixture(g({1:mesh(a,ShaderFile=sa)},[])),
                 gb:encode_graph_fixture(g({1:mesh(b,ShaderFile=sb)},[])),
                 sa:b'shader a',sb:b'shader b'}
        self.assertEqual(inspect_targets(decode(sources[ga]).root)[0]['model'],a)
        with tempfile.TemporaryDirectory() as tmp:
            root_dir=Path(tmp);offset=0
            catalog=Catalog.__new__(Catalog);catalog.root=root_dir
            catalog.toc=root_dir/'sdf.sdftoc';catalog.parts={};catalog.decoder=Decoder()
            catalog.db=sqlite3.connect(':memory:')
            catalog.db.execute('CREATE TABLE files(path TEXT PRIMARY KEY, folded TEXT, ext TEXT, payload TEXT)')
            raw=bytearray()
            for path,payload in sources.items():
                e=Entry(path,1,0,0,(Chunk(len(payload),len(payload),offset,0,0,None,0,()),),())
                catalog.db.execute('INSERT INTO files VALUES(?,?,?,?)',
                    (path,path.casefold(),Path(path).suffix,pack_entry(e)))
                raw.extend(payload);offset+=len(payload)
            (root_dir/'sdf-A-0000.sdfdata').write_bytes(raw)
            session=BrowserSession.__new__(BrowserSession);session.catalog=catalog
            try:
                review=session.review(dict(kind='character',root=root,path=root,paths=(a,b)))
                self.assertEqual(review['default_assembly'],-1)
                self.assertEqual(len(review['assembly_candidates']),2)
                choice=next(c for c in review['assembly_candidates'] if c['graphs']==[ga])
                checked=checked_for_choice(review,choice)
                self.assertEqual(set(checked),{a,ga,sa})
                manifest,_=catalog.extract(review,checked,root_dir/'out')
                self.assertTrue(all(r['result'] in ('extracted','not selected') for r in manifest['files']))
                for path in checked:self.assertEqual((root_dir/'out'/path).read_bytes(),sources[path])
                self.assertFalse((root_dir/'out'/b).exists())
            finally:catalog.close()
