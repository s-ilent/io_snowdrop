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

    def test_fresnel_requires_camera_and_tangent_normal(self):
        from io_snowdrop.bv2 import Record
        group=g({1:t(type='internal:CompoundInputs'),2:t(type='internal:CompoundOutputs'),
                 3:t(label='Vector/Dot'),4:t(label='Arithmetic/Saturate'),
                 5:t(label='Arithmetic/One Minus')},
                [(1,102,3,1),(1,101,3,2),(3,0,4,1),(4,0,5,1),(5,0,2,16283)])
        camera=g({1:t(type='internal:CompoundOutputs'),2:t(type='hlsl:Constants_LODCameraPosition'),
                  3:t(type='hlsl:Generator_WSPos'),4:t(label='Arithmetic/Subtract'),
                  5:t(label='Vector/Normalize')},
                 [(2,0,4,1),(3,0,4,2),(4,0,5,1),(5,0,1,16283)])
        ns={1:t(type='native:ShaderInputs'),2:t(type='hlsl:ObjectResult2'),
            3:t(label='Arithmetic/Multiply'),4:t(label='Arithmetic/Saturate'),5:t(label='Arithmetic/Lerp'),
            6:t(label='Arithmetic/Smoothstep'),7:t(label='Arithmetic/One Minus'),
            8:t(reference='float:1'),9:t(graph=group),10:t(graph=camera),
            11:t(name='shader/functions/tangent normal to world'),
            12:c(Record(64,(0,0,1)),'float3')}
        edges=[(3,0,2,1),(4,0,3,1),(1,104,3,2),(5,0,4,1),(1,123,5,1),
               (1,119,5,2),(6,0,5,3),(7,0,6,1),(8,0,6,2),(9,16283,6,3),
               (1,116,7,1),(10,16283,9,101),(11,16283,9,102),(12,0,11,101)]
        labels={104:'Alpha',123:'Fresnel_InOpacity',119:'Fresnel_OutOpacity',116:'Fresnel_Amount'}
        self.assertEqual(surface_routes(g(ns,edges),labels)['opacity']['mode'],'fresnel')
        ns[12]=c(Record(64,(1,0,0)),'float3')
        self.assertNotIn('opacity',surface_routes(g(ns,edges),labels))

    def test_thin_transmission_is_not_diffuse_alpha(self):
        ns={1:t(type='native:ShaderInputs'),2:t(type='hlsl:ObjectResult2'),
            3:t(name='shd_metadata average result'),4:t(label='Arithmetic/Saturate'),
            5:t(label='Arithmetic/Add'),6:t(label='Arithmetic/One Minus'),
            7:t(label='Arithmetic/Smoothstep'),8:t(name='shd_texture sampler'),
            9:t(label='Vector/Dot'),10:t(type='hlsl:Function#snowdrop/coreshaders/nodes/shader/constants/to sun direction.h'),
            11:c(TaggedFloat(0xb7333335),'float'),12:c(TaggedFloat(0x37333335),'float')}
        edges=[(3,16275,2,1012),(4,0,3,110),(5,0,4,1),(6,0,5,1),(7,0,5,2),
               (1,108,8,101),(8,16279,6,1),(11,0,7,1),(12,0,7,2),(9,0,7,3),(10,0,9,2)]
        routes=surface_routes(g(ns,edges),{108:'Material'})
        self.assertNotIn('opacity',routes)
        self.assertEqual(routes['transmission_opacity']['mode'],'sun_dependent')
        self.assertAlmostEqual(routes['transmission_opacity']['smoothstep'][0],-.1)
        self.assertNotIn('transmission_opacity',surface_routes(g(ns,edges),{108:'Color'}))
