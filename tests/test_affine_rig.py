"""Reference tests for the opt-in affine rig plan, without Blender."""
import unittest
from types import SimpleNamespace as N
import numpy as np
from io_snowdrop.affine_rig import build_plan,evaluate,factors,trs_error,TOL
from io_snowdrop.mmb24 import FormatError


def raw(m):return tuple(np.asarray(m).T.flatten())
def tx(x):
    m=np.eye(4);m[0,3]=x;return m


class AffineRigTests(unittest.TestCase):
    def test_shear_and_reflection_factor(self):
        m=np.array([[-2.,.4,0,3],[0,1.,.3,4],[0,0,2.,5],[0,0,0,1]])
        a,b=factors(m)
        self.assertLess(trs_error(a),TOL);self.assertLess(trs_error(b),TOL)
        np.testing.assert_allclose(a@b,m,atol=1e-12)

    def test_conflicting_bind_chains_and_dynamic_parent(self):
        local=np.diag([2.,1.,3.,1.]);r=np.eye(4);r[:2,:2]=[[.6,-.8],[.8,.6]];r[1,3]=.5
        bones=[N(parent=-1,matrix=raw(local)),N(parent=0,matrix=raw(r))]
        ib=np.eye(4);ib[0,1]=.25
        meshes=[N(name='a',palette=[(raw(ib),1)]),N(name='b',palette=[(raw(tx(2)),1)]),N(name='copy',palette=[(raw(ib),1)])]
        nodes,maps,g=build_plan(bones,meshes,['root','child']);poses,skin=evaluate(nodes)
        self.assertNotEqual(maps[0][1],maps[1][1]);self.assertEqual(maps[0],maps[2])
        self.assertTrue(all(trs_error(n.basis)<=TOL for n in nodes))
        np.testing.assert_allclose(poses[1],local@r,atol=1e-12)
        np.testing.assert_allclose(skin[maps[0][1]],g[1]@ib,atol=1e-12)
        np.testing.assert_allclose(skin[maps[1][1]],g[1]@tx(2),atol=1e-12)
        bases=[n.basis.copy() for n in nodes];changed=tx(3)@local;bases[0]=np.linalg.inv(nodes[0].rest)@changed
        _,skin=evaluate(nodes,bases)
        np.testing.assert_allclose(skin[maps[0][1]],changed@r@ib,atol=1e-12)
        np.testing.assert_allclose(skin[maps[1][1]],changed@r@tx(2),atol=1e-12)

    def test_compensated_controls_keep_helper_scale(self):
        parent=np.diag([2.,3.,4.,1.]);child=tx(.5);child[:3,:3]=[[0,-2,0],[1,0,0],[0,0,1]]
        bones=[N(parent=-1,matrix=raw(parent)),N(parent=0,matrix=raw(child))]
        ib=tx(.25);ib[0,1]=.2
        nodes,maps,g=build_plan(bones,[N(name='mesh',palette=[(raw(ib),1)])],['root','child'],compensate_scale=True)
        wanted=child.copy();wanted[:3,3]=[1,0,0]
        poses,skin=evaluate(nodes)
        np.testing.assert_allclose(g[1],wanted,atol=1e-12)
        np.testing.assert_allclose(poses[1],wanted,atol=1e-12)
        np.testing.assert_allclose(skin[maps[0][1]],wanted@ib,atol=1e-12)
        self.assertTrue(all(n.compensate_scale for n in nodes[:2]))
        self.assertFalse(any(n.compensate_scale for n in nodes[2:]))
        changed=np.diag([5.,6.,7.,1.]);bases=[n.basis.copy() for n in nodes];bases[0]=np.linalg.inv(nodes[0].rest)@changed
        wanted[0,3]=2.5
        _,skin=evaluate(nodes,bases)
        np.testing.assert_allclose(skin[maps[0][1]],wanted@ib,atol=1e-12)

    def test_conflicting_bind_inside_mesh_rejected(self):
        bones=[N(parent=-1,matrix=raw(np.eye(4)))];mesh=N(name='a',palette=[(raw(tx(1)),0),(raw(tx(2)),0)])
        with self.assertRaisesRegex(FormatError,'conflicting inverse binds within mesh'):build_plan(bones,[mesh],['root'])

    def test_source_control_shear_rejected(self):
        m=np.eye(4);m[0,1]=.5
        with self.assertRaisesRegex(FormatError,'source control requires shear'):build_plan([N(parent=-1,matrix=raw(m))],[],['root'])
