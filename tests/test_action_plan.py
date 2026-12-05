import unittest
from types import SimpleNamespace as N
import numpy as np
from io_snowdrop.action_plan import ActionPlan, default_trs, rotation_quaternion
from io_snowdrop.affine_rig import build_plan, evaluate
from io_snowdrop.acl5 import local_matrix
from io_snowdrop.mmb24 import FormatError
from test_acl5 import fixture


def raw(m):return tuple(np.asarray(m).T.flatten())
def clip():return N(acl=fixture(),names=('root',),parents=(-1,),frames=2,rate=60.)
def basis(row):return np.asarray(local_matrix((*row[4:7],row[3]),row[:3],row[7:]))


class ActionPlanTests(unittest.TestCase):
    def test_source_root_and_subset_default(self):
        m=np.eye(4);m[:3,:3]=[[0,-2,0],[1,0,0],[0,0,3]];m[:3,3]=[4,5,6]
        bones=[N(name='root',parent=-1,matrix=raw(m)),N(name='child',parent=0,matrix=raw(m))]
        nodes,_,_=build_plan(bones,[],['root','child']);p=ActionPlan(clip(),bones,[n.rest for n in nodes],True)
        times,rows=p.bake(24,3);np.testing.assert_allclose(times,[3,3.4]);self.assertTrue(np.all(np.sum(rows[0,:,3:7]*rows[1,:,3:7],axis=1)>=0))
        for i,row in enumerate(rows):
            poses,_=evaluate(nodes,[basis(r) for r in row]);expected=np.asarray(local_matrix(*p.acl.sample(i)[0]))
            np.testing.assert_allclose(poses[0],expected,atol=1e-12);np.testing.assert_allclose(poses[1],expected@m,atol=1e-12)

    def test_axis_permutation_and_reflection(self):
        m=np.diag([-1.,2.,3.,1.]);m[:3,3]=[2,3,4]
        bones=[N(name='root',parent=-1,matrix=raw(m)),N(name='child',parent=0,matrix=raw(m))]
        nodes,_,_=build_plan(bones,[],['root','child']);rests=[n.rest for n in nodes]
        a=ActionPlan(clip(),bones,rests,True)
        for legacy in (False,True):
            b=ActionPlan(clip(),bones,rests,False,legacy_axes=legacy)
            axis=np.array([[1 if legacy else -1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
            for frame in range(2):
                for x,y in zip(a.sample(frame),b.sample(frame)):np.testing.assert_allclose(axis@basis(x)@axis.T,basis(y),atol=1e-12)
        q,t,s=default_trs(raw(m));np.testing.assert_allclose(local_matrix(q,t,s),m,atol=1e-12)

    def test_quaternion_branches(self):
        for r in (np.eye(3),np.diag([1,-1,-1]),np.diag([-1,1,-1]),np.diag([-1,-1,1])):
            q=rotation_quaternion(r);np.testing.assert_allclose(np.asarray(local_matrix(q,[0]*3,[1]*3))[:3,:3],r,atol=1e-12)

    def test_bad_binding_and_timing(self):
        m=raw(np.eye(4));b=[N(name='wrong',parent=-1,matrix=m)]
        with self.assertRaisesRegex(FormatError,'incompatible'):ActionPlan(clip(),b,[np.eye(4)])
        b[0].name='root';a=ActionPlan(clip(),b,[np.eye(4)])
        with self.assertRaisesRegex(FormatError,'timing'):a.bake(0)
