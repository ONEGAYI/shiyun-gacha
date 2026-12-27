"""造型接口：同一份几何供离线巡览与 Blender 成片使用。"""
import math
import unittest

from kitchen import Kitchen


class Geometry(unittest.TestCase):
    def test_grid_seams_poles_and_winding(self):
        k=Kitchen()
        k.ell("丸子",(0,0,0),(1,1,1),"fff9d8",seg=18,rings=8)
        k.validate()
        part=k.parts[0]
        self.assertEqual(2+18*7,len(part.verts))
        self.assertEqual(252,k.summary()["triangles"])
        for a,b,c in part.faces:
            p,q,r=(part.verts[i] for i in (a,b,c))
            orient=sum(p[i]*(q[(i+1)%3]*r[(i+2)%3]-q[(i+2)%3]*r[(i+1)%3]) for i in range(3))
            self.assertGreater(orient,0)

    def test_local_colour_and_nested_rotations(self):
        k=Kitchen()
        with k.place((1,2,3),rot=(0,0,math.pi/2)):
            with k.place((2,0,0)):
                k.mesh("剖面",[(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],
                       lambda x,y,z:k.mix("#ffffff","110000",x))
        self.assertEqual([1,5,3],[round(v) for v in k.parts[0].verts[1]])
        self.assertEqual((17,0,0),tuple(k.parts[0].colors[1]))
        k.box("原点",(0,0,0),(2,2,2),"fffafa")
        self.assertEqual(-1, k.summary()['min'][2])

    def test_reusable_tableware_and_sweeps(self):
        k=Kitchen()
        k.plate()
        k.bowl()
        k.torus("细金线",(0,0,2),.42,.07,"fab143")
        k.tube("面条",[(1,2,0),(1,2,1),(1,3,1)],[.08,.1,.13],"ffd283")
        k.box("方丁",(0,0,0),(1,1,1),"a02022",bevel=.09)
        k.validate()
        data=k.summary()
        self.assertLess(data["triangles"],9000)
        self.assertAlmostEqual(data["min"][2],-6,places=2)
        self.assertLessEqual(max(data["max"][:2]),10.1)

    def test_reject_empty_and_invalid(self):
        k=Kitchen()
        with self.assertRaises(ValueError):
            k.validate()
        with self.assertRaises(ValueError):
            k.mesh("无效",[(0,0,0),(1,0,0),(1,math.nan,0)],[(0,1,2)],'000000')


if __name__=="__main__":
    unittest.main()
