"""对烘焙出的分镜轨道做几何验收。python -B tools/animatic/test_dive.py --stage ... --track ..."""
import argparse
from pathlib import Path

import numpy as np


def project(rows, xyz):
    delta = xyz - rows[:, :3]
    u, v, back = np.einsum("ijk,ik->ji", rows[:, 3:12].reshape(-1, 3, 3), delta)
    assert np.all(back < -.025)
    scale = -rows[:, 12] / back
    return np.column_stack((360 + scale*u, 800 - scale*v))


def verify(stage, track):
    d = np.fromfile(track, "<f4").reshape(285, 47).astype(float)
    old = np.fromfile(stage / "rail.bin", "<f4").reshape(250, 40)
    play = np.fromfile(stage / "acting/acting.bin", "<f4").reshape(232, 93)
    lead = np.fromfile(stage / "acting/lead.bin", "<f4").reshape(153, 32)
    glass = np.fromfile(stage / "optics.bin", "<f4").reshape(472, 3)
    assert np.isfinite(d).all() and (d[:, 44:] > 0).all() and (d[:, 46] <= 1).all()
    np.testing.assert_array_equal(d[:250, 31], old[:, 31])
    np.testing.assert_array_equal(d[284, :13], play[44, :13])
    np.testing.assert_array_equal(d[284, 44:], glass[284])
    axes = d[:, 3:12].reshape(-1, 3, 3)
    np.testing.assert_allclose(axes @ axes.transpose(0, 2, 1) - np.eye(3), 0, atol=1e-6)
    np.testing.assert_allclose(np.linalg.det(axes), 1, atol=1e-6)
    # 近 4° 的转角上限；位置平滑时也不能突然甩头。
    assert np.linalg.norm(np.diff(d[:, 3:12], axis=0), axis=1).max() < .095
    star = d[:, 13:16]
    xy = d[:, 16:18]
    np.testing.assert_allclose(xy[22], [498, 460], atol=1)
    np.testing.assert_allclose(d[80, 35:38], [0, 1, 0], atol=1e-5)
    assert np.all(np.diff(star[22:241, 1]) < 0)
    # 掠云允许短暂翻转构图，入湖后不再把星心拉到画顶。
    for i, j in ((22, 81), (98, 241)):
        y = xy[i:j, 1]
        rise = (np.maximum.accumulate(y) - y).max()
        assert rise < .01, (i, j, rise)
        assert np.linalg.norm(xy[i+10:j] - xy[i:j-10], axis=1).min() > 18
    np.testing.assert_allclose(project(d, star), xy, atol=.002)
    # 时钟会经过小数拍。和 Rail 一样线性插值，检查两条轨道之间的最大偏离。
    for t in (.25, .5, .75):
        sub = d[:249]*(1-t) + d[1:250]*t
        delta = project(sub, sub[:, 13:16]) - sub[:, 16:18]
        assert np.linalg.norm(delta, axis=1).max() < 2
    scale = .087/.374375
    np.testing.assert_allclose((star-d[:, :3])/scale, d[:, 35:38]-d[:, 32:35], atol=1e-5)
    np.testing.assert_allclose(((d[:, 32:35]-d[:, 35:38])*axes[:, 2]).sum(1), d[:, 38], atol=1e-5)
    np.testing.assert_allclose(np.linalg.norm(d[:, 18:20], axis=1), 1, atol=1e-6)
    tail = project(d[:241], star[:241]+[.295, 1, .087]) - xy[:241]
    np.testing.assert_allclose(tail / np.linalg.norm(tail, axis=1)[:, None], d[:241, 18:20], atol=1e-5)
    np.testing.assert_allclose(project(d[75:96], star[80]), d[75:96, 29:31], atol=.002)
    assert (d[22:249, 28] > 0).all() and not d[249:, 28].any()
    np.testing.assert_array_equal(d[240:, 40:44], np.tile(xy[240:], (1, 2)))
    assert np.linalg.norm(d[1:240, 42:44]-d[1:240, 40:42], axis=1).max() > 8

    # 9:20 的安全区在 9:16 居中扩宽后仍成立；取自实景盖、桌上红漆筷和左檐的世界坐标。
    lid = np.vstack((lead[:, 16:], play[:45, 29:45])).reshape(-1, 4, 4)
    peak = np.array([-.00661126, 1.2054789, .00220816, 1]) @ lid[:, :, :3]
    island = project(d[114:175], peak[27:88])
    assert np.all((island > [220, 950]) & (island < [450, 1170])), island[[0, -1]]
    assert (island[:, 1] - xy[114:175, 1]).min() > 260
    for i, j, point in ((174, 185, [-.215, 0, 1.185]), (187, 198, [-1.55, .48, -1.07]),
                        (195, 204, [-2.55, 3.3, -4.25])):
        p = project(d[i:j], point)
        assert np.all((p > [10, 10]) & (p < [710, 1590]), axis=1).sum() >= 7, (i, p)

    np.testing.assert_allclose(star[240:250], peak[153:163], atol=1e-6)
    assert (star[87:240, 1] > peak[:153, 1]).all()
    center = lid[153:, 3, :3] + lid[153:, 1, :3]
    lid_xy = project(d[240:], center)
    assert np.all((lid_xy > [200, 280]) & (lid_xy < [520, 1400]))
    travel = np.linalg.norm(np.diff(d[240:, :3], axis=0), axis=1)
    assert travel.max() < .46 and travel[11] > .12, travel
    assert np.linalg.norm(np.diff(d[240:, :3], n=2, axis=0), axis=1).max() < .1
    assert np.linalg.norm(np.diff(lid_xy, axis=0), axis=1).max() < 175
    assert np.abs(np.diff(d[240:, 44])).max() < .48
    print("PASS: camera, cloud, descent, island, dive, strike, recoil and acting join")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--track", type=Path, required=True)
    args = parser.parse_args()
    verify(args.stage, args.track)
