import unittest
from io_snowdrop.action_identity import bake_identity


class ActionIdentityTests(unittest.TestCase):
    def test_identity_is_deterministic(self):
        row=('root','root',-1,[1.,2.],[3.,4.])
        self.assertEqual(bake_identity([row],'axes','FULL'),
                         bake_identity([row],'axes','FULL'))

    def test_every_bake_input_participates(self):
        row=('root','root',-1,[1.,2.],[3.,4.])
        base=bake_identity([row],'axes','FULL')
        for i,new in enumerate(('renamed','other',0,[2.,1.],[4.,3.])):
            changed=list(row)
            changed[i]=new
            self.assertNotEqual(base,bake_identity([changed],'axes','FULL'))
        self.assertNotEqual(base,bake_identity([row],'other axes','FULL'))
        self.assertNotEqual(base,bake_identity([row],'axes','NONE'))
        self.assertNotEqual(base,bake_identity([row,row],'axes','FULL'))

    def test_nonfinite_values_rejected(self):
        with self.assertRaises(ValueError):
            bake_identity([('root','root',-1,[float('nan')],[])],'axes','FULL')


if __name__=='__main__':
    unittest.main()
