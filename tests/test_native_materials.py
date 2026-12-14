import unittest
from pathlib import Path
from types import SimpleNamespace as N
from io_snowdrop.bv2 import Table, Record
from io_snowdrop.native_materials import shader_inputs,material_records,roles_for,native_mapping,FIELDS,pbr_channels
from io_snowdrop.facial_stage import weight
from io_snowdrop.native_bindings import FacialInput
from io_snowdrop.mmb24 import FormatError
from test_native_bindings import t,c,g


class NativeMaterialTests(unittest.TestCase):
    def test_pin_labels_and_raw_data(self):
        shader=g({1:t(type='native:ShaderInputs',pins=Table((t(id=107,name='Color'),t(id=109,name='Hair Color Root')),()))},[])
        labels=shader_inputs(shader);self.assertEqual(labels[107],'Color')
        graph=g({2:t(type='prefab:MeshSkinned',ModelFile='art/model.mmb',MeshName='face',ShaderFile='shader'),3:c('art/tex.dds','texture'),4:c(Record(56,(1065353216,0,0)),'float3'),5:t(type='internal:CompoundInputs')},[(3,0,2,9107),(4,0,2,10109),(5,109,2,10193)])
        r=material_records(graph,{'shader':labels})[0];roles=roles_for(r)
        self.assertEqual(roles['base_color'],'art/tex.dds');self.assertEqual(roles['hair_root'],[1.,0.,0.,1.]);self.assertEqual(r['inputs'][-1]['source_pin'],109)
        self.assertEqual(r['inputs'][1]['value']['words'],[1065353216,0,0])

    def test_unnamed_shader_pins_keep_identity(self):
        shader=g({1:t(type='native:ShaderInputs',pins=Table((
            t(id=107,name='Color'),t(id=108),t(id=109)),()))},[])
        labels=shader_inputs(shader)
        self.assertEqual(labels,{107:'Color',108:None,109:None})
        graph=g({2:t(type='prefab:MeshSkinned',ModelFile='art/model.mmb',MeshName='face',ShaderFile='shader'),
                 3:c('art/color.dds','texture'),4:c('art/unknown.dds','texture')},
                [(3,0,2,9107),(4,0,2,9108),(4,0,2,9109)])
        row=material_records(graph,{'shader':labels})[0]
        self.assertEqual([(x['pin'],x['name']) for x in row['inputs']],
                         [(9107,'Color'),(9108,None),(9109,None)])
        roles=roles_for(row)
        self.assertEqual(roles['base_color'],'art/color.dds')
        self.assertEqual(roles['source_texture_9108'],'art/unknown.dds')
        self.assertEqual(roles['source_texture_9109'],'art/unknown.dds')

    def test_invalid_shader_pins_still_rejected(self):
        for pins in ((t(id=108),t(id=108,name='Color')),
                     (t(id=108,name=42),),(t(name='Color'),),('not a table',)):
            shader=g({1:t(type='native:ShaderInputs',pins=Table(pins,()))},[])
            with self.assertRaisesRegex(FormatError,'invalid shader input declaration'):
                shader_inputs(shader)

    def test_dry_material_trace(self):
        ns={1:t(type='native:ShaderInputs'),2:t(type='internal:Reroute'),3:t(type='internal:Compound',name='shd_texture sampler'),4:t(type='internal:TypeSelectByLabel',label='Vector/Split4'),5:t(type='internal:Compound',name='shd_metadata average result'),6:t(type='internal:Group',editorData=t(nodeName='shd_asset wetness')),7:t(type='internal:SharedBuiltin',reference='float:0')}
        es=[(1,108,2,128),(2,0,3,101),(3,16283,4,4),(4,1,6,102),(6,16282,5,103),(4,0,5,104)]
        self.assertEqual(pbr_channels(g(ns,es),{108:'Material'}),{'roughness':'G','metallic':'R'})
        es[-1]=(7,0,5,104);self.assertEqual(pbr_channels(g(ns,es),{108:'Material'}),{'roughness':'G','metallic':0.})
        self.assertEqual(pbr_channels(g(ns,es),{108:'Other'}),{'metallic':0.})

    def test_duplicate_mapping_and_conflict(self):
        a=N(name='face',metadata={'lod':0},**{k:[] for k in FIELDS});b=N(**vars(a));d=N(**vars(a));d.positions=[(1,2,3)]
        paths=[Path('a.mmb'),Path('b.mmb'),Path('d.mmb')];decoded=[(p,[],b'', [m]) for p,m in zip(paths,[a,b,d])]
        record=dict(model='art/a.mmb',mesh='face',inputs=[])
        out=native_mapping(decoded,[record]);self.assertEqual(out['a:face'],out['b:face']);self.assertEqual(out['d:face'],{})
        with self.assertRaisesRegex(FormatError,'ambiguous native material target'):native_mapping(decoded,[record,record])
        with self.assertRaisesRegex(FormatError,'no matching'):native_mapping(decoded,[dict(record,model='x.mmb')])

    def test_facial_stage(self):
        def src(component,mirror):return FacialInput('face','root',component,(0.,)*3,(2.,)*3,mirror)
        self.assertEqual(weight(src('tx',1),(.25,0,0),(0,0,0),(2,2,2)),-.25)
        self.assertEqual(weight(src('tx',2),(.25,0,0),(0,0,0),(2,2,2)),0.)
        self.assertEqual(weight(src('ry',1),(0,0,0),(0,.2,0),(2,2,2)),-1.)
        self.assertEqual(weight(src('sz',0),(0,0,0),(0,0,0),(2,2,2.25)),.25)
