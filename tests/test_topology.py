import unittest
from types import SimpleNamespace
from io_snowdrop.topology import reconstruct, tangent_correction


def seam():
    return SimpleNamespace(positions=[(0,0,0),(1,0,0),(0,1,0),(1,0,0),(0,0,0),(1,-1,0)],
                           triangles=[(0,1,2),(3,4,5)], normals=[(0,0,1)]*6,
                           weights=[((0,1.),)]*6, colors=[], extra_colors=[],
                           morphs={'test':[(0,0,0)]*6},
                           uv_layers=[[(0,0),(1,0),(0,1),(1,1),(0,1),(1,0)]],
                           tangents=[(1,0,0,1)]*3+[(0,1,0,-1)]*3)


class TopologyTests(unittest.TestCase):
    def test_join_preserves_source_corners(self):
        m=seam();t=reconstruct(m)
        self.assertEqual(t.points,[0,1,2,5])
        self.assertEqual(t.triangles,[(0,1,2),(1,0,3)])
        self.assertEqual(t.corners,[(0,1,2),(3,4,5)])
        self.assertEqual(t.joined_edges,1)
        self.assertEqual(m.triangles,[(0,1,2),(3,4,5)])
        self.assertNotEqual(m.tangents[0],m.tangents[4])

    def test_disabled_preserves_render_indices(self):
        m=seam();t=reconstruct(m,enabled=False)
        self.assertEqual(t.points,list(range(len(m.positions))))
        self.assertEqual(t.triangles,m.triangles)
        self.assertEqual(t.corners,m.triangles)
        self.assertEqual(t.joined_edges,0)
        self.assertEqual(t.diagnostic,'')
        self.assertEqual(reconstruct(m).joined_edges,1)

    def test_preserve_incompatible_point_data(self):
        for field,value in [('normals',(0,1,0)),('weights',((1,1.),))]:
            m=seam();getattr(m,field)[4]=value
            self.assertEqual(reconstruct(m).joined_edges,0)
        m=seam();m.morphs['test'][4]=(0,0,1)
        self.assertEqual(reconstruct(m).joined_edges,0)
        m=seam();m.extra_colors=[[(1,1,1,1)]*6];m.extra_colors[0][4]=(0,1,1,1)
        self.assertEqual(reconstruct(m).joined_edges,0)

    def test_reject_duplicate_faces(self):
        m=seam();m.positions[5]=m.positions[2]
        self.assertEqual(reconstruct(m).joined_edges,0)
        self.assertIn('duplicate',reconstruct(m).diagnostic)

    def test_tangent_rotation_and_parity(self):
        self.assertEqual(tangent_correction((0,0,1),(0,1,0,-1),(1,0,0),1),(0.,1.,-1))
        self.assertEqual(tangent_correction((0,0,1),(1,0,0,1),(1,0,0),1),(1.,0.,1))
        self.assertIsNone(tangent_correction((0,0,1),(0,0,1,1),(1,0,0),1))

if __name__=='__main__':unittest.main()
