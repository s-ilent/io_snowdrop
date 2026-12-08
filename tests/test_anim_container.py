import struct
import unittest
from dataclasses import replace
from types import SimpleNamespace as N
from io_snowdrop.anim_container import parse,inspect_binding,bind_locals,animation_binding
from io_snowdrop.mmb24 import FormatError


def fixture(names=('root','child'),parents=(-1,0)):
    n=len(names);acl=struct.pack('<IIIHH',16,0,0xac10ac10,5,0)
    data=b'ANIM'+struct.pack('<Iff7I',23,60,1/60,2,0,2,5,2,n,0)
    data+=b'TYPE'+bytes([36]*n)+b'PRNT'+struct.pack(f'<{n}h',*parents)
    for tag in (b'TRAI',b'ROTI',b'SCAI'):
        data+=tag+struct.pack(f'<{n}H',*(range(n) if tag!=b'SCAI' else [65535]*n))
    return data+struct.pack('<I',len(acl))+acl+b'NAME'+b''.join(n.encode()+b'\0' for n in names)+b'PART\0\0\0\0'


class AnimContainerTests(unittest.TestCase):
    def test_envelope(self):
        c=parse(fixture());self.assertEqual(c.names,('root','child'));self.assertEqual(c.indices[2],(65535,65535));self.assertEqual(c.suffix,b'PART\0\0\0\0')

    def test_bad_track_bank(self):
        d=bytearray(fixture());struct.pack_into('<H',d,d.index(b'TRAI')+4,3)
        with self.assertRaisesRegex(FormatError,'track bank'):parse(d)

    def test_truncated(self):
        for n in (5,44,70,len(fixture())-9):
            with self.subTest(n=n),self.assertRaises(FormatError):parse(fixture()[:n])

    def test_duplicate_and_cycle(self):
        for d in (fixture(('root','root')),fixture(parents=(1,0))):
            with self.assertRaises(FormatError):parse(d)

    def test_subset_and_reordered_target(self):
        c=parse(fixture());bones=[N(name='root',parent=-1),N(name='extra',parent=0),N(name='child',parent=0)]
        b=inspect_binding(c,bones);self.assertTrue(b.compatible);self.assertEqual(b.source_to_target,(0,2));self.assertEqual(b.missing_target,('extra',))
        self.assertEqual(bind_locals(c,bones,[1,2],[3,4,5]),[1,4,2])

    def test_parent_conflict(self):
        c=parse(fixture());bones=[N(name='root',parent=-1),N(name='child',parent=-1)]
        self.assertEqual(inspect_binding(c,bones).parent_conflicts,(('child','root',None),))
        with self.assertRaisesRegex(FormatError,'incompatible'):bind_locals(c,bones,[1,2],[3,4])

    def test_identity_wrappers(self):
        clip=parse(fixture(('scene','grp_skeleton','root','child'),(-1,0,1,2)))
        bones=[N(name='root',parent=-1),N(name='child',parent=0)]
        acl=N(bones=4,frames=clip.frames,rate=clip.rate,states=[0]*12)
        self.assertFalse(inspect_binding(clip,bones).compatible)
        b=animation_binding(clip,bones,acl)
        self.assertTrue(b.compatible)
        self.assertEqual(b.source_to_target,(None,None,0,1))
        self.assertEqual(b.identity_wrappers,('scene','grp_skeleton'))
        acl.states[1]=2
        self.assertFalse(animation_binding(clip,bones,acl).compatible)
        acl.states[1]=1
        self.assertFalse(animation_binding(clip,bones,acl).compatible)

    def test_wrapper_does_not_hide_branch_or_internal_reparent(self):
        bones=[N(name='root',parent=-1),N(name='child',parent=0)]
        for names,parents in ((('scene','root','child','extra'),(-1,0,1,0)),
                              (('root','wrapper','child'),(-1,0,1))):
            clip=parse(fixture(names,parents))
            acl=N(bones=len(names),frames=clip.frames,rate=clip.rate,states=[0]*(3*len(names)))
            self.assertFalse(animation_binding(clip,bones,acl).compatible)

    def test_extra_source(self):
        c=parse(fixture());bones=[N(name='root',parent=-1)]
        self.assertEqual(inspect_binding(c,bones).extra_source,('child',));self.assertFalse(inspect_binding(c,bones).compatible)
