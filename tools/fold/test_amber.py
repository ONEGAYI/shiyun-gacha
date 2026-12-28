"""Blender 后台执行。检查实际打键后的蜡、箔、纸和碗的相对位置，不需要渲染。"""
from math import cos, dist, sin
from pathlib import Path
import sys

import numpy as np


def points(obj, graph):
    obj = obj.evaluated_get(graph)
    m = np.array(obj.matrix_world)
    co = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
    obj.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def clear_paper(f, page, xyz, name):
    # 任一分离轴即可证明整片未切入纸（含 .08 的厚度和纹饰），允许扣在盖上。
    dx, dy = page.direction
    x, y, z = xyz.T
    r = dx*x + dy*y - 10
    w = dy*x - dx*y
    for lid in (False, True):
        if lid:
            r = r - page.height*cos(page.angle)
            z = z - page.height*sin(page.angle)
        a = page.angle + (page.fold if lid else 0)
        u, h = r*cos(a) + z*sin(a), z*cos(a) - r*sin(a)
        length = page.outline(lid)[2][1]
        if (h.min() >= .0799 or h.max() <= -.0799 or u.min() >= length or
                u.max() <= .09 or w.min() >= 9.84 or w.max() <= -9.84):
            continue
        if lid and page.side >= 2:
            width = 9.84 + (.36-9.84)*(u-.09)/(length-.09)
            if (w-width).min() >= 0 or (w+width).max() <= 0:
                continue
        raise AssertionError((f, name, '纸', page.side, lid, h.min(), h.max()))


def verify():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import bpy
    from mathutils import Euler
    from tools.fold import score, amber

    s = bpy.context.scene
    bind = amber.bind()
    for f in range(score.COUNT):
        bind(f)
    moon = s.objects['月牙']
    support = s.objects['托圈']
    circle = s.objects['月痕']
    wax, foil = list(circle.children), list(moon.children)
    assert len(wax) >= 4 and len(foil) >= 4
    actors = wax + foil + [o for o in s.objects if o.name.startswith('碎金')]
    for f in range(score.COUNT):
        s.frame_set(f + 1)
        graph = bpy.context.evaluated_depsgraph_get()
        base = np.array([0., 0., score.bed(f)])
        assert dist(moon.matrix_world.translation, score.moon(f).xyz) < .001
        assert dist(support.matrix_world.translation, base + [0, 0, .24]) < .001
        if f == 0:
            # 01 的四芒约 73 × 75 px，保留同长的横、纵两臂。
            lens = score.camera(f)
            uv = [lens.project(p) for p in points(s.objects['四芒'], graph)]
            w, h = np.ptp(uv, axis=0) * (941, 1672)
            assert .89 < w/h < 1.12, (w, h)
        if f in (239, 245):
            light = amber.surface(bpy.data.materials['瓷下回光'])['Emission Strength']
            assert (light.default_value > .1) == (f == 239)
        meal = score.meal(f)
        pose = np.array(Euler((meal.tilt*.5, meal.tilt, meal.turn)).to_matrix())
        paper = [score.page(i, f) for i in range(4)]
        pieces = {}
        if 206 <= f <= 218:
            # 取实际承力面的径向截线，检查绕回底纸时是否穿进纸脊。
            profile = points(support, graph) - base
            section = profile[(abs(profile[:, 1]) < .0001) & (profile[:, 0] > 0)]
        for o in (actors if f >= 138 else foil):
            xyz = points(o, graph) - base
            pieces[o] = xyz
            size = np.ptp(xyz, axis=0).max()
            if o in wax + foil and 155 <= f <= 218:
                assert size > .18, (f, o.name, '整片消失', size)
            if size < .0001:
                continue
            if f <= score.SLAP:
                for page in paper:
                    clear_paper(f, page, xyz, o.name)
            if f >= 165:
                local = (xyz + base - meal.xyz) @ pose
                radius = np.linalg.norm(local[:, :2], axis=1)
                assert (radius.min() > 9.65 or local[:, 2].min() > 7.8 or
                        local[:, 2].max() < 0), (f, o.name, '穿过食器包络')
                assert xyz[:, 2].min() > .0599, (f, o.name, '穿底纸')
            if 206 <= f <= 218:
                ledge = np.interp(np.linalg.norm(xyz[:, :2], axis=1), section[:, 0], section[:, 2])
                gap = (xyz[:, 2]-ledge).min()
                assert gap >= 0, (f, o.name, '穿过纸脊', gap)
            if o.name.startswith('碎金') and f >= 218:
                lens = score.camera(f)
                cx, cy = lens.project(base + (0, 0, .062))
                for pt in xyz + base:
                    x, y = lens.project(pt)
                    if 218 <= f <= 225:
                        assert ((x-cx)/.115)**2 + ((y-cy)/.044)**2 > 1, (f, o.name, '遮挡月痕')
                    if f >= 239:
                        assert not (0 <= x <= 1 and 0 <= y <= 1), (f, o.name, '碎金未收住')
        if f in (155, 171, 183, 194, 203, 218, 221, 239):
            cloud = np.vstack([pieces[o] for o in wax + foil])
            print(f, '月印', cloud.min(0), cloud.max(0))
            if f == 155:
                assert abs(cloud[:, 2].min() - 8.64) < .001
                assert np.ptp(cloud[:, 2]) > .4
                mark = np.vstack([pieces[o] for o in foil])
            if f == 171:
                assert np.ptp(cloud[:, 0]) > 7.4 and np.ptp(cloud[:, 2]) > 1
            if f == 183:
                assert cloud[:, 2].min() > 18.55
            if f == 194:
                assert np.ptp(cloud[:, 0]) > 18
                assert all(np.ptp(pieces[o], axis=0).max() < 1.6 for o in wax + foil)
            if f >= 218:
                assert cloud[:, 2].max() < .11
                ring = np.vstack([pieces[o] for o in wax])
                r = np.linalg.norm(ring[:, :2], axis=1)
                assert r.min() > 3.4 and r.max() < 3.65
                restored = np.vstack([pieces[o] for o in foil])
                assert np.ptp(restored, axis=0)[0] > 4
                # 月牙与四芒必须以同一组相似变换回嵌，不可丢一瓣、误翻面或拼错位。
                z = (restored[:, 0]+1j*restored[:, 1]) / (mark[:, 0]+1j*mark[:, 1])
                assert np.max(abs(z-z.mean())) < .0001, (f, '压痕变形')
                seat = points(support, graph) - base
                ledge = np.linalg.norm(seat[np.isclose(seat[:, 2], .24), :2], axis=1)
                assert ledge.min() < 4 and ledge.max() > 4.38
                assert np.linalg.norm(seat[:, :2], axis=1).min() >= 3.64
                if f == 221:
                    gap = meal.xyz[2] - base[2] - seat[:, 2].max()
                    assert abs(gap - 7.3) < .001
                if f == 239:
                    assert dist(meal.xyz, support.matrix_world.translation) < .001
    print('AMBER OK', flush=True)


if __name__ == '__main__':
    verify()
