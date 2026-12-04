import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from io_snowdrop.presentation import blender_uv, bone_categories, alternate_sections, TextureLookup
from io_snowdrop.mmb24 import FormatError


class PresentationTests(unittest.TestCase):
    def test_uv(self):
        uv=[(0.,0.),(.25,.8),(2.,-1.)]
        self.assertEqual(blender_uv(uv),[(0.,1.),(.25,1.-.8),(2.,2.)])
        self.assertEqual(uv[0],(0.,0.))

    def test_bone_categories(self):
        names=['root','def_head','def_headSquash_up','def_L_eye','def_L_frontHairs_0','def_L_index_0','def_L_index_0_corrective','def_vfx_0']
        parents=[-1,0,1,2,1,0,5,0]
        bones=[SimpleNamespace(name=n,parent=p) for n,p in zip(names,parents)]
        self.assertEqual(bone_categories(bones),['Body','Body','Face','Face','Hair','Fingers','Correctives','Technical'])

    def test_alternates(self):
        def section(name,model='chr_rayman_01_rig_realtime'):
            return SimpleNamespace(path=Path(model+'.mmb'),mesh=SimpleNamespace(name=name))
        a,b,c,d=section('msh_hair'),section('msh_helico'),section('msh_hair_helico'),section('msh_helico','other')
        self.assertEqual(alternate_sections([a,b,c,d]),{id(b),id(c)})
        self.assertEqual(alternate_sections([b,c,d]),set())

    def test_texture_resolution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'a').mkdir();(root/'b').mkdir();p=root/'a'/'tex.png';p.touch()
            lookup=TextureLookup(root)
            self.assertEqual(lookup.resolve('tex.dds'),p)
            self.assertEqual(lookup.resolve('a/tex.png'),p)
            (root/'b'/'tex.png').touch()
            self.assertIsNone(TextureLookup(root).resolve('tex.dds'))
            self.assertEqual(TextureLookup(root).resolve('a/tex.png'),p)

    def test_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FormatError):TextureLookup(tmp).resolve('../outside.png')
