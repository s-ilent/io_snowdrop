import copy
import unittest
from pathlib import Path
from io_snowdrop.assembly import assemble, material_roles
from io_snowdrop.mmb24 import decode
from test_import import fixture


class AssemblyTests(unittest.TestCase):
    def setUp(self):
        a=decode(fixture());b=copy.deepcopy(a)
        self.a=Path('body.mmb');self.b=Path('hair.mmb')
        self.decoded=[(self.a,*a),(self.b,*b)]

    def test_identical(self):
        s=assemble(self.decoded);self.assertEqual(len(s),1)
        self.assertEqual(s[0].sources,[self.a,self.b])
        self.assertEqual(len(assemble(self.decoded,deduplicate=False)),2)

    def test_geometry_difference(self):
        self.decoded[1][3][0].positions[0]=(0.,0.,1.)
        self.assertEqual(len(assemble(self.decoded)),2)

    def test_morph_difference(self):
        self.decoded[1][3][0].morphs['smile'][0]=(0.,0.,0.)
        self.assertEqual(len(assemble(self.decoded)),2)

    def test_material_difference(self):
        self.assertEqual(len(assemble(self.decoded,{'body:mesh':{'base_color':'a.png'}})),2)

    def test_lod_difference(self):
        self.decoded[1][3][0].metadata['lod']=1
        self.assertEqual(len(assemble(self.decoded)),2)

    def test_same_file_preserved(self):
        self.assertEqual(len(assemble([self.decoded[0],self.decoded[0]])),2)

    def test_empty_override(self):
        mesh=self.decoded[0][3][0];mesh.name='msh_head'
        self.assertEqual(material_roles(mesh,'chr_rayman_01',{})['base_color'],'raymanbody_d.dds')
        self.assertEqual(material_roles(mesh,'chr_rayman_01',{'msh_head':{}}),{})

    def test_face_atlas(self):
        mesh=self.decoded[0][3][0]
        for name in ('msh_teeth_up','msh_teeth_dn','msh_tongue','msh_eyeball'):
            mesh.name=name; roles=material_roles(mesh,'chr_rayman_01',{})
            self.assertEqual(roles['base_color'],'raymanbody_d.dds')
            self.assertNotIn('normal',roles)
        self.assertEqual(roles['iris_offset'],'raymanbody_irisoffset.dds')

    def test_hair_preview(self):
        mesh=self.decoded[0][3][0];mesh.name='msh_hair'
        roles=material_roles(mesh,'chr_rayman_01',{})
        self.assertEqual(roles['hair_alpha'],'rayman_01_hair_m.dds')
        self.assertNotIn('base_color',roles)
        self.assertEqual(len(roles['base_tint']),4)
