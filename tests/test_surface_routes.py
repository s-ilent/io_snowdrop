import unittest
from io_snowdrop.bv2 import TaggedFloat, compact_float_candidate, decode, Table, Special
from io_snowdrop.surface_routes import constant_fields, parameter, resolve_constant, surface_routes
from test_bv2 import fixture
from test_native_bindings import t,g,c


class SurfaceTests(unittest.TestCase):
    def test_compact_float_candidate_preserves_atom(self):
        cases={0x3e000001:1.,0x3c000001:.5,0x348f5c29:.04,0x42800001:5.,
               0x4323d70d:6.28,0xb7333335:-.1,1:0.}
        for word,expected in cases.items():
            d=decode(fixture([],[(0,[1,0,word])]))
            atom=d.root.array[0]
            self.assertIsInstance(atom,TaggedFloat)
            self.assertEqual(atom.word,word)
            self.assertAlmostEqual(compact_float_candidate(word),expected,places=6)
            self.assertEqual(d.records[0].words[-1],word)
        self.assertEqual(float(TaggedFloat(0x3e000001)),.125)

    def test_parameter_does_not_guess_integer_float(self):
        self.assertIsNone(parameter({'inputs':[dict(name='Alpha',value_type='float',value=15)]},'Alpha'))
        fields=constant_fields(c(TaggedFloat(0x3e000001),'float'))
        self.assertEqual(fields['value'],.125)
        self.assertEqual(parameter({'inputs':[dict(name='Alpha',**fields)]},'Alpha'),1.)

    def test_compound_default_and_parent_override(self):
        default=g({2:t(type='internal:CompoundDefaults'),3:c(TaggedFloat(0x3e000001),'float')},[(3,0,2,105)])
        inner=g({1:t(type='internal:CompoundInputs',defaults=default)},[])
        self.assertEqual(resolve_constant([(inner,None)],1,105)['scalar_candidate'],1.)
        parent=g({4:t(graph=inner),5:c(TaggedFloat(0x3c000001),'float')},[(5,0,4,105)])
        self.assertEqual(resolve_constant([(parent,None),(inner,4)],1,105)['scalar_candidate'],.5)
        unknown=g({4:t(graph=inner),5:t(type='dynamic')},[(5,0,4,105)])
        self.assertIsNone(resolve_constant([(unknown,None),(inner,4)],1,105))

    def test_alpha_route_is_not_inferred_by_filename(self):
        ns={1:t(type='native:ShaderInputs'),2:t(name='shd_texture sampler'),
            3:t(label='Arithmetic/Multiply'),4:t(name='shd_interleaved dither'),
            5:t(type='hlsl:ObjectResult2')}
        edges=[(1,101,2,101),(1,104,3,1),(2,16279,3,2),(3,0,4,101),(4,16283,5,1)]
        self.assertEqual(surface_routes(g(ns,edges),{101:'Color',104:'Alpha'}),
                         {'opacity':{'texture':'Color','channel':'A','mode':'dither'}})
        self.assertEqual(surface_routes(g(ns,edges),{101:'Normal',104:'Alpha'}),{})

    def test_shared_state_array_with_holes(self):
        from io_snowdrop.graph_bindings import graph_nodes
        node=t(type='native:Constant',value=1)
        root=t(nodesById=Table((),((0,t(type='other')),)),
               sharedStates=Table((node,),()),
               sharedStatesById=Table((Special(0),0),((7,'float:1'),)))
        result=graph_nodes(root)
        self.assertEqual(result[1],node)
        self.assertEqual(result[7].get('reference'),'float:1')
        self.assertEqual(result[0].get('type'),'other')
