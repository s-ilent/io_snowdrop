import unittest
from sdf_asset_browser import CharacterIndex, preferred_models, model_label

class Rayman11Tests(unittest.TestCase):
    def test_main_and_shop(self):
        root='game/characters/chr_rayman_11'
        main=root+'/rig/chr_her_rayman_11_rig.mmb'
        shop=root+'/rig/chr_her_rayman_11_costumeshop_rig.mmb'
        paths=[shop,main]
        row=CharacterIndex(paths).search('rayman 11')[0][0]
        self.assertEqual(preferred_models(row['root'],row['paths']),[main])
        self.assertEqual(model_label(main,[main]),'Main body')
        self.assertEqual(model_label(shop,[main]),'Costume shop — model')
    def test_ambiguous_or_no_main(self):
        root='game/chr_foo';main=root+'/rig/chr_foo_rig.mmb'
        self.assertEqual(preferred_models(root,[main,root+'/rig/chr_foo_rig_realtime.mmb']),[])
        self.assertEqual(preferred_models(root,[root+'/rig/chr_foo_costumeshop_rig.mmb']),[])
    def test_companions_must_match_folder_and_extension(self):
        root='game/chr_barbara_01';main=root+'/rig/chr_barbara_01_rig_realtime.mmb'
        hair=root+'/rig/chr_barbara_01_rig_realtime_hair.mmb'
        self.assertEqual(preferred_models(root,[hair,main,root+'/other/chr_barbara_01_rig_realtime_hair.mmb',root+'/rig/chr_barbara_01_rig_realtime_clothes.bvm']),[main,hair])
if __name__=='__main__': unittest.main()
