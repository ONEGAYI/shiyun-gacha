"""母型可在 Blender 内直接 check()；命令行同时验证午、晚市的手机模型。"""
import unittest

import numpy as np


def _form(p):
    """13 × 4.5 为标称尺寸；其他区间取自俯、侧、底三个角度的实物轮廓。"""
    cols = p.shape[1]
    assert np.isfinite(p).all()
    assert np.allclose(p[:, 0], p[:, -1])
    assert np.allclose(p, p[:, ::-1]*[-1, 1, 1])
    assert np.allclose(p[[0, -1]], p[[0, -1], :1])
    x, y, z = np.moveaxis(p, -1, 0)
    assert np.all(np.diff(y, axis=0) > 0)
    assert np.allclose([np.ptp(y), np.ptp(x)], [13, 4.5], atol=.01)
    width = np.ptp(x, axis=1)
    spine = y[:, 0]
    assert abs(spine[width.argmax()]) < .35
    assert -3.5 < y.min() < -2.8
    shoulder, neck, handle = np.interp([2., 6., 8.8], spine, width)
    assert 2.9 < shoulder < 3.8
    assert 1.2 < neck < handle < 1.75

    # 内胆至外底的胎厚、舟口深度，以及弯颈之后仍可辨认的柄槽。
    mid = cols//2
    lip = cols//4
    i, j = [np.abs(spine-h).argmin() for h in (0, 8)]
    assert .28 < z[i, mid] < .46
    assert 1.2 < z[i, lip]-z[i, mid] < 1.8
    assert .10 < z[j, lip]-z[j, mid] < .32
    assert .23 < z[j, mid]-z[j, 0] < .47
    assert 3.45 < z.max() < 4.8
    # 沿侧影找回凹，唇口转过前后两端时不可出现折角缺口。
    for end in (spine < -2.3, spine > 9.0):
        top = z[end].max(1)
        envelope = np.minimum(np.maximum.accumulate(top), np.maximum.accumulate(top[::-1])[::-1])
        assert (envelope-top).max() < .022

    # 与 kiln.Scene.add 一致的绕序；仅首尾两圈收极点，其他网格无退化。
    a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, :-1], p[1:, 1:]
    n1, n2 = np.cross(b-a, c-a), np.cross(d-b, c-b)
    assert np.all(np.linalg.norm(n1[1:], axis=-1) > 1e-9)
    assert np.all(np.linalg.norm(n2[:-1], axis=-1) > 1e-9)
    assert np.all((n1[1:-1]*n2[1:-1]).sum(-1) > 0)
    assert n1[i, mid, 2] > 0 > n1[i, 0, 2]

    # 均匀瓷胎的重心投影要落在平底内，不能支在一点上或向柄端倒。
    v1, v2 = (a*n1).sum(-1), (b*n2).sum(-1)
    volume6 = (v1+v2).sum()
    assert volume6 > 0
    center = ((a+b+c)*v1[..., None] + (b+c+d)*v2[..., None]).sum((0, 1))/(4*volume6)
    assert z.min() == 0
    foot = p[z == 0]
    assert np.ptp(foot[:, 0]) >= 1.35 and np.ptp(foot[:, 1]) >= 2.25
    assert foot[:, 1].min() < center[1] < foot[:, 1].max()-.10, center
    # 足迹向匙尖、弯颈收圆，不要在底面压出矩形的直角。
    for end in (foot[:, 1] < -.85, foot[:, 1] > 2.15):
        assert np.ptp(foot[end, 0]) < .80


def check():
    from rice_spoon import border, surface

    low, high = surface(), surface(dense=True)
    _form(low)
    _form(high)
    np.testing.assert_allclose(high[::4, ::4], low, atol=.002)
    # 共用纹样在同一坐标上左右对称；即便投影重合也不染到背面。
    x = np.linspace(-2.25, 2.25, 401)
    u, v = np.meshgrid(x*.08, [0., 0.])
    inside = np.zeros_like(u, dtype=bool)
    inside[0] = True
    band = border(u, v, inside, np.zeros_like(u))
    np.testing.assert_allclose(band[:, ::-1], band, atol=1e-10)
    assert band[0].max() > .9 and not band[1].any()


class RiceSpoonTest(unittest.TestCase):
    def test_form(self):
        check()

    def test_market(self):
        from market import Scene, sides, turn

        for name in ('atlunch', 'atdinner'):
            scene = Scene(name)
            sides(scene)
            parts = sorted(scene.parts, key=lambda part: -part[-1][1])
            if name == 'atlunch':
                self.assertEqual([part[4] for part in parts[:3]], ['wood', 'wood', 'spoon'])
            (p, n, _, tri, _, _), = [part for part in parts if part[4] == 'spoon']
            local = (p-[.73, 0, 1.03]) @ turn(.626)
            length, width = np.ptp(local[..., 2]), np.ptp(local[..., 0])
            # 从匙心向后 6 cm，旧版拉长的圆碟仍宽约 2.3 cm，没有收颈。
            neck = abs(-local[..., 2]*13/length-6) < .35
            self.assertLess(np.ptp(local[neck, 0])*13/length, 1.65)
            self.assertAlmostEqual(length/width, 13/4.5, places=2)
            self.assertGreater(np.hypot(p[..., 0], p[..., 2]).min(), 1.02)
            self.assertEqual(p[..., 1].min(), 0)
            belly = np.ptp(local[..., 0], axis=1).argmax()
            self.assertGreater(n[belly, p.shape[1]//2, 1], .98)
            from rice_spoon import surface
            np.testing.assert_allclose(local, surface()[..., [0, 2, 1]]*[1, 1, -1]*length/13,
                                       atol=1e-8)
            self.assertEqual(len(tri), 2*(len(p)-2)*(p.shape[1]-1))

    def test_cobalt_on_inside_of_both_rims(self):
        from glaze import porcelain
        from kiln import grid, turn, unit
        from market import Scene, spoon

        scene = Scene('atlunch')
        spoon(scene)
        (p, n, _, _, kind, (w, h)), = scene.parts
        u, v = np.linspace(0, 1, w), np.linspace(0, 1, h)
        samples = grid(p, u, v)
        color = porcelain(kind, samples, unit(grid(n, u, v)), np.zeros((h, w)))
        cobalt = color[..., 2]-color[..., 0] > 24
        # 从肚到柄都有连贯弦纹；腹底留白。
        assert cobalt[h//4:5*h//6, w//4:w//2].any(1).all()
        assert cobalt[h//4:5*h//6, w//2:3*w//4].any(1).all()
        assert not cobalt[:, :w//6].any()
        # 两端转角也应有一圈约 1 mm 的白瓷包边，不能把青花刷到外壁。
        local = (samples-[.73, 0, 1.03]) @ turn(.626)/.08
        corner = abs(local[..., 0]-.45) < .02
        v = local[..., 2]
        assert .055 < v[corner].max()-v[corner & cobalt].max() < .25
        assert .055 < v[corner & cobalt].min()-v[corner].min() < .25
        # 梅花与两侧的弦纹之间留一圈白地。
        margin = (abs(local[..., 0]) > 1.2) & (abs(local[..., 0]) < 1.32) & (abs(v) < .94)
        assert not cobalt[margin].any()


if __name__ == '__main__':
    unittest.main()
