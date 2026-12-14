import struct
import unittest
from pathlib import Path
from dataclasses import replace
from io_snowdrop.mmb24 import Bone,Mesh,FormatError
from io_snowdrop.skeleton_merge import merge_compatible

I=tuple(float(i%5==0) for i in range(16))
A=struct.pack('<12f',1,0,0,0,1,0,0,0,1,0,0,0)


def fixtures():
    a=[Bone('root',I,-1,0),Bone('hair',I,0,65535),Bone('hand',I,0,65535)]
    b=[Bone('root',I,-1,0),Bone('hand',I,0,65535)]
    mesh=Mesh('glove',[(0,0,0)],[],[],[],[],[],[((1,1.),)],((I,1),),{}, {})
    return [(Path('body'),a,A,[]),(Path('glove'),b,A,[mesh])]


class MergeTests(unittest.TestCase):
    def test_remap_no_mutation(self):
        decoded=fixtures();bones,converted,aux,report=merge_compatible(decoded)
        self.assertEqual([b.name for b in bones],['root','hair','hand'])
        self.assertEqual(report['files'][1]['file_to_canonical'],[0,2])
        self.assertEqual(converted[1][3][0].weights,[((2,1.),)])
        self.assertEqual(converted[1][3][0].palette,((I,2),))
        self.assertEqual(decoded[1][3][0].weights,[((1,1.),)])
        self.assertEqual(decoded[1][3][0].palette,((I,1),))
        self.assertEqual(aux[0],tuple(tuple(I[j*4+i] for j in range(4)) for i in range(4)))

    def test_roundoff_and_conflict(self):
        decoded=fixtures();b=decoded[1][1]
        b[1]=replace(b[1],matrix=I[:1]+(1e-14,)+I[2:])
        self.assertLessEqual(merge_compatible(decoded)[3]['max_local_delta'],1e-10)
        b[1]=replace(b[1],matrix=I[:1]+(.01,)+I[2:])
        with self.assertRaisesRegex(FormatError,'local transform'):merge_compatible(decoded)

    def test_incompatible_names_parents_and_auxiliary(self):
        decoded=fixtures();b=decoded[1][1];b[1]=replace(b[1],name='other')
        with self.assertRaisesRegex(FormatError,'superset'):merge_compatible(decoded)
        decoded=fixtures();b=decoded[0][1];b[2]=replace(b[2],parent=1)
        with self.assertRaisesRegex(FormatError,'parent'):merge_compatible(decoded)
        decoded=fixtures();p,b,_,m=decoded[1];decoded[1]=(p,b,struct.pack('<12f',*([2.]*12)),m)
        with self.assertRaisesRegex(FormatError,'auxiliary transform'):merge_compatible(decoded)

    def test_unused_conflicts_use_geometry_owner_independent_of_order(self):
        decoded=fixtures()
        # Hair-only selected geometry does not use the hand local.
        p,b,a,_=decoded[0]
        hair=replace(decoded[1][3][0],name='hair',weights=[((1,1.),)],palette=((I,1),))
        b[2]=replace(b[2],matrix=I[:12]+(2.,)+I[13:])
        decoded[0]=(p,b,a,[hair])
        for inputs in (decoded,list(reversed(decoded))):
            bones,converted,aux,report=merge_compatible(inputs,allow_unused_pose_differences=True)
            self.assertEqual(bones[2].matrix,I)
            self.assertEqual(report['unused_pose_resolutions'][0]['owner'],'glove')
            self.assertEqual(b[2].matrix[12],2.)

    def test_conflicting_weighted_ancestor_rejected(self):
        decoded=fixtures();p,b,a,_=decoded[0]
        hair=replace(decoded[1][3][0],name='hair',weights=[((1,1.),)],palette=((I,1),))
        decoded[0]=(p,b,a,[hair])
        b[0]=replace(b[0],matrix=I[:12]+(2.,)+I[13:])
        with self.assertRaisesRegex(FormatError,'geometry-dependent local transform'):
            merge_compatible(decoded,allow_unused_pose_differences=True)

    def test_no_owner_rejected(self):
        decoded=fixtures();p,b,a,m=decoded[1]
        b[1]=replace(b[1],matrix=I[:12]+(2.,)+I[13:])
        decoded[1]=(p,b,a,[])
        with self.assertRaisesRegex(FormatError,'no geometry-dependent owner'):
            merge_compatible(decoded,allow_unused_pose_differences=True)

class UnionTests(unittest.TestCase):
    def parts(self):
        # Body, hat, tail: all share a non-root joint, each adds a branch.
        def trans(x,y,z):
            return I[:12]+(x,y,z,1.)
        root=Bone('root',I,-1,65535)
        shared=Bone('joint',trans(0.,1.,0.),0,65535)
        def part(path,names):
            bs=[root,shared]+[Bone(n,trans(1.,0.,0.),i+1,65535) for i,n in enumerate(names)]
            mesh=replace(fixtures()[1][3][0],name=path,
                         positions=[(1.,2.,3.)],palette=((I,len(bs)-1),),
                         weights=[((len(bs)-1,1.),)])
            return Path(path),bs,b'', [mesh]
        return [part('body',['body_joint','body_tip']),part('hat',['hat_joint']),part('tail',['tail_joint','tail_tip'])]

    def test_union_deterministic_preserves_file_locals_and_skin(self):
        from itertools import permutations
        from io_snowdrop.rig import source_globals,skin_positions
        decoded=self.parts()
        expected=None
        for order in permutations(decoded):
            bones,converted,aux,report=merge_compatible(order,allow_union=True)
            signature=[(b.name,b.parent,b.matrix) for b in bones]
            if expected is None:expected=signature
            self.assertEqual(signature,expected)
            self.assertEqual(len(bones),7)
            self.assertEqual(report['mode'],'union')
            self.assertEqual(len(report['added_bones']),3)
            for old,new,mapping in zip(order,converted,report['files']):
                self.assertIs(old[1],new[1])
                self.assertEqual([bones[i].name for i in mapping['file_to_canonical']],[b.name for b in old[1]])
                self.assertEqual(skin_positions(old[3][0],source_globals(old[1])),
                                 skin_positions(new[3][0],source_globals(bones)))
                self.assertEqual(new[3][0].palette[0][0],old[3][0].palette[0][0])

    def test_union_requires_explicit_enable(self):
        with self.assertRaisesRegex(FormatError,'superset'):
            merge_compatible(self.parts())

    def test_reject_root_only_and_disconnected_components(self):
        p=self.parts()
        path,bs,aux,meshes=p[1]
        bs[1]=replace(bs[1],name='unrelated')
        with self.assertRaisesRegex(FormatError,'non-root'):
            merge_compatible(p,allow_union=True)

    def test_reject_conflicting_shared_parent(self):
        p=self.parts()
        p[1][1][1]=replace(p[1][1][1],parent=-1)
        # Add another shared non-root control so connectivity is not the issue.
        p[0][1].append(Bone('bridge',I,0,65535))
        p[1][1].append(Bone('bridge',I,0,65535))
        with self.assertRaisesRegex(FormatError,'parent'):
            merge_compatible(p,allow_union=True)

    def test_reject_conflicting_shared_active_transform(self):
        p=self.parts()
        p[1][1][1]=replace(p[1][1][1],matrix=I[:12]+(2.,0.,0.,1.))
        with self.assertRaisesRegex(FormatError,'geometry-dependent'):
            merge_compatible(p,allow_union=True,allow_unused_pose_differences=True)

    def test_reject_conflicting_auxiliary_even_in_union(self):
        p=self.parts()
        for j,raw in enumerate((A,struct.pack('<12f',*([2.]*12)))):
            path,bs,_,meshes=p[j];bs[1]=replace(bs[1],auxiliary_index=0)
            p[j]=(path,bs,raw,meshes)
        with self.assertRaisesRegex(FormatError,'auxiliary transform'):
            merge_compatible(p,allow_union=True)

    def test_transitive_overlap_and_remapped_animation_subset(self):
        from types import SimpleNamespace
        from io_snowdrop.anim_container import inspect_binding
        p=self.parts()
        # Tail has no non-root overlap with body, but shares hat_joint with hat.
        bs=p[2][1]
        bs[1]=replace(bs[1],name='hat_joint',parent=0,matrix=p[1][1][2].matrix)
        # Retain consistent shared parent by changing the hat branch to root.
        p[1][1][2]=replace(p[1][1][2],parent=0)
        bones,converted,aux,report=merge_compatible(p,allow_union=True)
        for _,bs,_,_ in p:
            clip=SimpleNamespace(names=tuple(b.name for b in bs),parents=tuple(b.parent for b in bs))
            self.assertTrue(inspect_binding(clip,bones).compatible)

    def test_affine_animation_with_distinct_per_mesh_inverse_binds(self):
        import numpy as np
        from io_snowdrop.affine_rig import build_plan,evaluate,matrix
        from io_snowdrop.rig import source_globals,skin_positions,names_for,rows
        p=self.parts()
        # Each component has a different original inverse bind for the same
        # shared bone. Canonical indices must not collapse their bind chains.
        for i,(path,bs,aux,meshes) in enumerate(p):
            bind=I[:12]+(.25*i,0.,0.,1.)
            meshes[0]=replace(meshes[0],palette=((bind,1),(I,len(bs)-1)),
                              weights=[((1,.25),(len(bs)-1,.75))])
        bones,converted,_,report=merge_compatible(p,allow_union=True)
        meshes=[row[3][0] for row in converted]
        nodes,maps,_=build_plan(bones,meshes,names_for(bones))
        self.assertEqual(len({mp[1] for mp in maps}),3)
        # Move and rotate the shared joint, animate each unique branch, and
        # compare native affine-plan skin matrices with each file's own oracle.
        local=[matrix(b.matrix) for b in bones]
        for i,m in enumerate(local):
            theta=.15*(i+1)
            c,s=np.cos(theta),np.sin(theta)
            m[:3,:3]=np.array([[c,-s,0],[s,c,0],[0,0,1]])@m[:3,:3]
            m[:3,3]+=(.01*i,.02*i,-.03*i)
        bases=[np.linalg.inv(n.rest)@(local[i] if n.parent<0 else nodes[n.parent].rest@local[i])
               if i<len(bones) else n.basis for i,n in enumerate(nodes)]
        _,skin=evaluate(nodes,bases)
        for (path,bs,_,old),new,mp,record in zip(p,meshes,maps,report['files']):
            want=skin_positions(old[0],source_globals(bs,[local[i].tolist() for i in record['file_to_canonical']]))
            pos=np.array((*new.positions[0],1.))
            actual=sum(w*(skin[mp[i]]@pos)[:3] for i,w in new.weights[0])
            np.testing.assert_allclose(actual,want[0],atol=1e-10,rtol=0)
