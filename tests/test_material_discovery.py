import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch

from io_snowdrop.assembly import FIELDS
from io_snowdrop.material_discovery import resolve_materials, inferred_root, graph_targets
from io_snowdrop.presentation import TextureLookup
from test_native_bindings import t,g


class MaterialDiscoveryTests(unittest.TestCase):
    def fixture(self,root,folder='chr_test'):
        p=root/'steambot/baked/art/characters'/folder/'rig'/'model.mmb'
        p.parent.mkdir(parents=True,exist_ok=True);p.touch()
        m=N(name='face',metadata={'lod':0},**{k:[] for k in FIELDS})
        return p,m

    def graph(self,root,name,model):
        p=root/(name+'.mgraphobject');p.write_bytes(Path(model).name.encode())
        return p,dict(model=model,mesh='face',shader='test',node=1,inputs=[
            dict(pin=9100,name='Color',value_type='texture',value='art/a.dds')])

    def resolve(self,decoded,graphs,root):
        rows={str(p):r for p,r in graphs}
        with patch('io_snowdrop.material_discovery.decode',return_value=N(root=None)), \
             patch('io_snowdrop.material_discovery.graph_targets',return_value=[(r['model'],r['mesh']) for r in rows.values()]), \
             patch('io_snowdrop.material_discovery.load_materials',side_effect=lambda path,**kwargs:[rows[str(path)]]):
            warnings=[]
            result,sources,provenance=resolve_materials(decoded,root=root,graph_paths=[p for p,_ in graphs],diagnostics=warnings)
        return result,sources,provenance,warnings

    def test_source_target_not_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p,m=self.fixture(root)
            exact=self.graph(root,'unrelated_name',p.relative_to(root).as_posix())
            wrong=self.graph(root,'model_visuals','steambot/baked/art/characters/other/rig/model.mmb')
            result,_,provenance,warnings=self.resolve([(p,[],b'',[m])],[exact,wrong],root)
            self.assertEqual(result['model:face']['base_color'],'art/a.dds')
            self.assertEqual(provenance['model:face'][0]['graph'],str(exact[0]))
            self.assertFalse(warnings)

    def test_ambiguous_bindings_require_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p,m=self.fixture(root);target=p.relative_to(root).as_posix()
            a=self.graph(root,'a',target);b=self.graph(root,'b',target)
            b[1]['inputs'][0]['value']='art/b.dds'
            result,_,provenance,warnings=self.resolve([(p,[],b'',[m])],[a,b],root)
            self.assertFalse(result);self.assertFalse(provenance)
            self.assertTrue(any('conflicting native material' in x for x in warnings))

    def test_exact_duplicate_geometry_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p,m=self.fixture(root);q=p.with_name('hair.mmb');q.touch()
            graph=self.graph(root,'graph',p.relative_to(root).as_posix())
            n=N(**vars(m))
            result,_,provenance,_=self.resolve([(p,[],b'',[m]),(q,[],b'',[n])],[graph],root)
            self.assertEqual(result['model:face'],result['hair:face'])
            self.assertEqual(provenance['hair:face'][0]['duplicate_of'],'model:face')
            n.extra_colors=[(1,0,0)]
            result,_,_,_=self.resolve([(p,[],b'',[m]),(q,[],b'',[n])],[graph],root)
            self.assertNotIn('hair:face',result)

    def test_exact_native_texture_before_flat_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'art').mkdir();p=root/'art/Tex.png';p.touch()
            (root/'tex.dds').touch()
            lookup=TextureLookup(root,strict_resource_paths=True)
            self.assertEqual(lookup.resolve('art/tex.dds'),p)
            self.assertIsNone(lookup.resolve('different/tex.dds'))

    def test_explicit_graph_target_types(self):
        root=g({1:t(type='prefab:MeshSkinned',ModelFile='art/model.mmb',MeshName='face',ShaderFile='shader'),
                2:t(type='other',ModelFile='art/other.mmb',MeshName='face',ShaderFile='shader')},[])
        self.assertEqual(graph_targets(root),[('art/model.mmb','face')])
