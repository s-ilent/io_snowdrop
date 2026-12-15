import unittest,json
from pathlib import Path
from io_snowdrop.bv2 import TaggedInt,TaggedFloat,Special
from io_snowdrop.character_assembly import inspect_targets
from io_snowdrop.section_visibility import build_section_index,section_record,summarize_sections
from test_native_bindings import g,t,c

MODEL='art/chr/body.mmb'
ALIAS='ART/CHR/BODY.MMB'
HAIR='art/chr/hair.mmb'
OTHER='other/body.mmb'
GRAPH='graphs/visuals.mcompoundnode'
SHOP='graphs/shop.mcompoundnode'
A=Path('/cache/body.mmb')
B=Path('/cache/hair.mmb')

def target(model,mesh='head',**kwargs):
    return t(type='prefab:MeshSkinned',ModelFile=model,MeshName=mesh,**kwargs)

def plan(graphs):
    return {'rows':[{'path':MODEL,'requested':[ALIAS]},{'path':HAIR,'requested':[]},
                    {'path':OTHER,'requested':[]}],'assembly_graphs':graphs}

class SectionEvidenceTests(unittest.TestCase):
    def test_raw_fields_and_named_input(self):
        root=g({1:target(MODEL,Visible=TaggedInt(60,0),Enable=Special(1)),
                2:t(type='internal:Compound',name='character_prop_visibility_by_skeleton')},
               [(2,16283,1,0)])
        row=inspect_targets(root)[0]
        self.assertEqual(row['visibility_values'],[
            {'field':'Visible','value':{'kind':'tagged_int','word':60,'mode':0}},
            {'field':'Enable','value':{'kind':'special','index':1}}])
        self.assertEqual(row['incoming'][0]['name'],'character_prop_visibility_by_skeleton')
        self.assertTrue(row['conditional_prop'])
        json.dumps(row,allow_nan=False)

    def test_constant_preserved_not_evaluated(self):
        root=g({1:target(MODEL),2:c(TaggedFloat(0x3e000001),'float')},[(2,0,1,0)])
        row=inspect_targets(root)[0]
        self.assertEqual(row['incoming'][0]['constant']['value']['word'],0x3e000001)
        idx=build_section_index(plan({GRAPH:[row]}),[GRAPH],{MODEL:A})
        self.assertEqual(section_record(idx,[A],'head')['status'],'candidate_visibility')
        self.assertEqual(section_record(idx,[A],'head')['runtime_visibility'],'not evaluated')

    def test_dedup_aliases_preserve_all_nodes_and_graph_scope(self):
        rows=inspect_targets(g({1:target(ALIAS),2:target(HAIR),
                                3:target(MODEL,Visible=0),4:target(OTHER)},[]))
        shop=inspect_targets(g({8:target(MODEL,Visible=1)},[]))
        idx=build_section_index(plan({GRAPH:rows,SHOP:shop}),[GRAPH],{MODEL:A,HAIR:B})
        record=section_record(idx,[A,B,A],'head')
        self.assertEqual(record['sources'],[str(A),str(B)])
        self.assertEqual({r['node'] for r in record['targets']},{1,2,3})
        self.assertEqual({r['source_graph'] for r in record['targets']},{GRAPH})
        self.assertEqual(record['status'],'candidate_visibility')
        self.assertEqual(len(section_record(idx,[A],'head')['targets']),2)

    def test_missing_or_empty_target_never_implies_visibility(self):
        rows=inspect_targets(g({1:target(MODEL,''),2:target(MODEL,'different')},[]))
        idx=build_section_index(plan({GRAPH:rows}),[GRAPH,SHOP],{MODEL:A})
        record=section_record(idx,[A],'head')
        self.assertEqual(record['status'],'unreferenced_in_selected_graphs')
        self.assertEqual(record['targets'],[])
        summary=summarize_sections(idx,[record])
        self.assertEqual(summary['unmatched_target_count'],2)
        self.assertEqual(summary['missing_graph_evidence'],[SHOP])

    def test_material_pin_is_not_visibility_proof(self):
        rows=inspect_targets(g({1:target(MODEL),2:c(1,'integer')},[(2,0,1,9107)]))
        idx=build_section_index(plan({GRAPH:rows}),[GRAPH],{MODEL:A})
        row=section_record(idx,[A],'head')
        self.assertEqual(row['status'],'referenced_no_recognized_visibility')
        self.assertEqual(summarize_sections(idx,[row])['unmatched_target_count'],0)

if __name__=='__main__':
    unittest.main()
