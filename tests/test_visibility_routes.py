import json
import unittest
from pathlib import Path
from io_snowdrop.bv2 import Table, Record, Special, TaggedInt
from io_snowdrop.character_assembly import inspect_targets
from io_snowdrop.section_visibility import build_section_index, section_record, summarize_sections


def t(**kw):return Table((),tuple(kw.items()))
def c(value,kind):return t(type='native:Constant',value=value,valueType=kind)
def g(nodes,edges):return t(nodesById=Table((),tuple(nodes.items())),connectionsById=Table(tuple(Record(48,e) for e in edges),()))
M='art/chr/body.mmb'
H='art/chr/hair.mmb'
G='graphs/main.mcompoundnode'
S='graphs/shop.mcompoundnode'
A=Path('/cache/body.mmb')
B=Path('/cache/hair.mmb')
def mesh(model=M,name='head',**kw):return t(type='prefab:MeshSkinned',ModelFile=model,MeshName=name,**kw)
def plan(graphs):return {'rows':[{'path':M,'requested':[M.upper()]},{'path':H,'requested':[]}],'assembly_graphs':graphs}


class VisibilityRouteTests(unittest.TestCase):
    def test_named_input_through_reroute(self):
        ns={1:mesh(),2:t(type='internal:Reroute'),
            3:t(type='internal:CompoundInputs',pins=Table((t(id=106,name='Armor Visibility'),),()))}
        r=inspect_targets(g(ns,[(3,106,2,128),(2,0,1,0)]))[0]
        self.assertEqual(r['visibility_trace']['kind'],'declared_input')
        self.assertEqual(r['visibility_trace']['input_name'],'Armor Visibility')
        self.assertEqual(len(r['visibility_trace']['route']),2)
        self.assertFalse(r['conditional_prop'])

    def test_named_prop_preserves_controls(self):
        ns={1:mesh(),2:t(type='internal:Compound',name='character_prop_visibility_by_skeleton'),
            3:c('def_rope_0','string'),4:c(Special(1),'bool'),
            5:t(type='internal:CompoundInputs',pins=Table((t(id=101,name='Skeleton'),),()))}
        r=inspect_targets(g(ns,[(2,16283,1,0),(3,0,2,103),(4,0,2,101),(5,101,2,104)]))[0]
        trace=r['visibility_trace']
        self.assertTrue(r['conditional_prop'])
        self.assertEqual(trace['bone']['value'],'def_rope_0')
        self.assertEqual(trace['allow']['token'],1)
        self.assertEqual(trace['skeleton']['input_name'],'Skeleton')
        json.dumps(r,allow_nan=False)

    def test_ambiguous_and_cycle_not_evaluated(self):
        ns={1:mesh(),2:t(type='internal:Reroute'),3:c(Special(1),'bool')}
        r=inspect_targets(g(ns,[(2,0,1,0),(2,0,2,128)]))[0]
        self.assertEqual(r['visibility_trace']['kind'],'cycle')
        r=inspect_targets(g(ns,[(2,0,1,0),(3,0,1,0)]))[0]
        self.assertEqual(r['visibility_trace']['kind'],'ambiguous')
        self.assertFalse(r['conditional_prop'])

    def test_literal_tokens_not_boolean_guesses(self):
        rows=inspect_targets(g({1:mesh(),2:c(Special(1),'bool')},[(2,0,1,0)]))
        idx=build_section_index(plan({G:rows}),[G],{M:A})
        r=section_record(idx,[A],'head')
        self.assertEqual(r['status'],'literal_visibility')
        self.assertEqual(r['targets'][0]['visibility_trace']['token'],1)
        self.assertEqual(r['runtime_visibility'],'not evaluated')

    def test_conflicting_deduplicated_tokens_and_alias(self):
        rows=inspect_targets(g({1:mesh(M.upper()),2:mesh(H),3:c(Special(1),'bool'),4:c(Special(2),'bool')},
                               [(3,0,1,0),(4,0,2,0)]))
        idx=build_section_index(plan({G:rows,S:rows}),[G],{M:A,H:B})
        r=section_record(idx,[A,B,A],'head')
        self.assertEqual(r['status'],'candidate_visibility')
        self.assertEqual(len(r['targets']),2)
        self.assertEqual({x['source_graph'] for x in r['targets']},{G})

    def test_missing_graph_distinct_from_missing_target(self):
        rows=inspect_targets(g({1:mesh(name='')},[]))
        idx=build_section_index(plan({G:rows}),[G,S],{M:A})
        r=section_record(idx,[A],'head')
        self.assertEqual(r['status'],'unknown_graph_evidence')
        self.assertEqual(summarize_sections(idx,[r])['unmatched_target_count'],1)
        idx=build_section_index(plan({G:rows}),[G],{M:A})
        self.assertEqual(section_record(idx,[A],'head')['status'],'unreferenced_in_selected_graphs')

    def test_tagged_field_preserved(self):
        r=inspect_targets(g({1:mesh(Visible=TaggedInt(60,0))},[]))[0]
        self.assertEqual(r['visibility_values'],[{'field':'Visible','value':{'kind':'tagged_int','word':60,'mode':0}}])
        self.assertEqual(r['visibility_trace']['kind'],'unconnected')
        json.dumps(r,allow_nan=False)


if __name__=='__main__':unittest.main()
