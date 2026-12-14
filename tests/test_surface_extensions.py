"""Additional material source routing and scalar reference tests."""
import unittest
from io_snowdrop.bv2 import Table,Record
from io_snowdrop.surface_extensions import extension_routes,hair_detail_sample,sheen_sample,emission_sample

def t(**kwargs):return Table((),tuple(kwargs.items()))
def graph(nodes,edges):
    return t(nodesById=Table((),tuple(nodes.items())),connectionsById=Table(tuple(Record(48,tuple(e)) for e in edges),()))

class SurfaceExtensionTests(unittest.TestCase):
    def test_hair_variation(self):
        route={'roughness_span':.15,'reflection_span':.02,'reflection_bounds':[.02,.08]}
        for a,b in zip(hair_detail_sample(0,.45,.08,route),(.3,.06)):
            self.assertAlmostEqual(a,b)
        for a,b in zip(hair_detail_sample(1,.9,.07,route,1),(.5,.12)):
            self.assertAlmostEqual(a,b)
    def test_emission_reference(self):
        self.assertEqual(emission_sample((.2,.4,.6),(1,.5,0),1,2,True),(.4,.4,0))
        self.assertEqual(emission_sample((.2,.4,.6),(1,.5,0),1,2,False),(2,1,0))
    def test_sheen_reference(self):
        self.assertEqual(sheen_sample((0,0,0),(1,1,1),1,.5,1),(0,0,0))
        self.assertEqual(sheen_sample((0,0,0),(1,1,1),0,.5,1,.25),(.25,.25,.25))
    def test_disconnected_and_changed_emission(self):
        code="float3 EmiCalc(float3 aEmiTex, float3 aEmiCol, float aMulInt, float aIntensity, float aUseTexture) { float3 finalEmi = aUseTexture ? lerp(aEmiTex, aEmiTex*aEmiCol, aMulInt) : aEmiCol; return finalEmi * aIntensity; }"
        ns={1:t(type='native:ShaderInputs'),2:t(type='internal:Compound',name='shd_texture sampler'),3:t(type='hlsl:Function',code=code),4:t(type='internal:Compound',name='shd_metadata average result'),5:t(type='hlsl:ObjectResult2')}
        labels={101:'Emissive',102:'Emi_Color',103:'Emi_ColorMul',104:'Emi_Intensity',105:'Emi_UseTexture'}
        edges=[(1,101,2,101),(2,16278,3,0),*( (1,101+p,3,p) for p in range(1,5)),(3,5,4,112),(4,16283,5,1007)]
        self.assertFalse(extension_routes(graph(ns,edges),labels)['emission']['connected_to_object_result'])
        self.assertTrue(extension_routes(graph(ns,edges+[(4,16272,5,1015)]),labels)['emission']['connected_to_object_result'])
        ns[3]=t(type='hlsl:Function',code=code.replace('aIntensity;', 'aIntensity*2;'))
        self.assertNotIn('emission',extension_routes(graph(ns,edges),labels))
    def test_unconnected_metadata(self):
        ns={1:t(type='hlsl:ObjectResult2'),2:t(type='internal:Compound',name='shd_metadata average result')}
        self.assertEqual(extension_routes(graph(ns,[]),{}),{})
