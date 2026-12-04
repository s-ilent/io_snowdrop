import unittest
from io_snowdrop.bv2 import Table,Record,Special
from io_snowdrop.graph_bindings import graph_nodes
from io_snowdrop.native_bindings import associations,FacialInput
from io_snowdrop.material_channels import unpack_normal_and_ao,hair_channels
from io_snowdrop.mmb24 import FormatError


def t(**kw):return Table((),tuple(kw.items()))
def c(value,kind):return t(type='native:Constant',value=value,valueType=kind)
def g(nodes,edges,**kw):return t(nodesById=Table((),tuple(nodes.items())),connectionsById=Table(tuple(Record(48,e) for e in edges),()),**kw)


class NativeBindingTests(unittest.TestCase):
    def test_shared_states(self):
        state=c(0.,'float');graph=t(nodesById=Table((Special(0),state),()),sharedStates=Table((state,),()),sharedStatesById=Table((),((42,0),(43,'float:0'))))
        ns=graph_nodes(graph);self.assertEqual(ns[1],state);self.assertEqual(ns[42],state);self.assertEqual(ns[43].get('reference'),'float:0')

    def test_trace_and_material(self):
        v=Record(56,(0,0,0));s=Record(56,(1073741824,)*3)
        group=g({3:t(type='internal:CompoundInputs'),4:t(type='internal:CompoundOutputs')},[(3,101,4,16283)])
        nodes={10:t(type='internal:Compound',name='blendshape_driver_mirrorable'),11:t(type='internal:Compound',name='skeleton_bone_selector_by_name'),12:c('face','string'),13:c('root','string'),14:c(v,'float3'),15:c(s,'float3'),16:c(1,'integer'),17:t(type='internal:Group',graph=group),18:t(type='prefab:BlendShapes',ModelFile='model',MeshName='head',BlendShapeNames=Table(('shape',),())),19:t(type='prefab:MeshSkinned',ModelFile='model',MeshName='head',ShaderFile='shader'),20:c('tex.dds','texture')}
        edges=[(11,16283,10,101),(12,0,11,104),(13,0,11,103),(14,0,10,104),(15,0,10,103),(16,0,10,105),(10,16280,17,101),(17,16283,18,1000),(20,0,19,9107)]
        shapes,mats=associations(g(nodes,edges));self.assertEqual(shapes[0][-1],FacialInput('face','root','rx',(0.,)*3,(2.,)*3,1));self.assertEqual(mats[0][-1],((9107,'tex.dds'),))
        with self.assertRaises(FormatError):associations(g(nodes,edges[:-2]))

    def test_channels(self):
        self.assertEqual(unpack_normal_and_ao((0,128/255,.5,128/255)),((0.,0.,1.),.5))
        n,ao=unpack_normal_and_ao((0,0,1,1));self.assertEqual(n[2],0.);self.assertGreater(n[0],0);self.assertLess(n[1],0)
        self.assertEqual(hair_channels((.1,.2,.3,.4)),dict(root_to_tip=.1,id=.2,depth=.3,alpha=.4))
        with self.assertRaises(FormatError):unpack_normal_and_ao((0,0,0,2))
