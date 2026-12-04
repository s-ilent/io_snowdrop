import unittest
from sdf_asset_browser import CharacterIndex, preferred_models, matches

class BrowserTests(unittest.TestCase):
    def test_groups_and_search(self):
        root='game/art/characters/chr_barbara_01'
        p=[root+'/rig/chr_barbara_01_rig_realtime.mmb',root+'/rig/chr_barbara_01_rig_realtime_hair.mmb',root+'/rig/chr_barbara_01_costumeshop_rig_realtime_hair.mmb']
        idx=CharacterIndex(p+['other/'+p[0],'game/maps/123/entities/opaque.mmb'])
        rows,n=idx.search('Barbara 01 hair');self.assertEqual(n,1);self.assertEqual(rows[0]['paths'],tuple(sorted(p)))
        self.assertEqual(preferred_models(root,p),p[:2])
        rows,n=idx.search('barbara',limit=1);self.assertEqual(n,2);self.assertEqual(len(rows),1)
        self.assertNotEqual(rows,idx.search('barbara',offset=1,limit=1)[0])
        self.assertTrue(matches('chr_rayman_01_rig_realtime.mmb','Rayman realtime'))
    def test_no_guess_for_variants(self):
        root='game/chr_other';self.assertEqual(preferred_models(root,[root+'/costume.mmb']),[])

if __name__=='__main__':unittest.main()
