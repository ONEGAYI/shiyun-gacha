"""V15《偷看一眼》：从同一组世界轨道重构穿云、留湖、触梁和连续后坐。"""
import argparse
from pathlib import Path

import numpy as np


# 与 tools/art/motion/sky.py、heaven.glsl 共用的云洞轴。深度在云内用空中单位。
AXIS = np.array([.295, 1., .087])
SCALE = .087 / .374375
HANDLE = np.array([-.00661126, 1.2054789, .00220816, 1.])


def ramp(a, b, n):
    t = np.clip((n-a)/(b-a), 0., 1.)
    return t*t*(3-2*t)


def curve(keys):
    """各列独立的保形 Hermite 曲线，每个整数拍采一次，避免过冲。"""
    keys = np.asarray(keys, float)
    time, values = keys[:, 0], keys[:, 1:]
    width = np.diff(time)[:, None]
    rate = np.diff(values, axis=0)/width
    m = np.zeros_like(values)
    a, b = rate[:-1], rate[1:]
    np.divide(2*a*b, a+b, out=m[1:-1], where=a*b > 0)
    m[0], m[-1] = rate[0], rate[-1]
    n = np.arange(time[0], time[-1]+1)
    i = np.searchsorted(time, n, side="left").clip(1)-1
    t = (n[:, None]-time[i, None])/width[i]
    h = t*t*(3-2*t)
    return (values[i]*(1-h) + values[i+1]*h +
            width[i]*t*(1-t)*((1-t)*m[i]-t*m[i+1]))


def project(row, p):
    u, v, back = row[3:12].reshape(3, 3) @ (p-row[:3])
    return np.array([360-u*row[12]/back, 800+v*row[12]/back])


def unit(p):
    return p / np.linalg.norm(p)


def aim(row, p, x, y):
    # 绕光心做最短旋转：让真实世界点 p 对准传感器上的 (x,y)，保留原轨的滚转。
    axes = row[3:12].reshape(3, 3)
    before = axes @ unit(p-row[:3])
    after = unit(np.array([x-360, 800-y, -row[12]]))
    a, b, c = np.cross(before, after)
    skew = np.array([[0, -c, b], [c, 0, -a], [-b, a, 0]])
    axes[:] = (np.eye(3) + skew + skew @ skew/(1 + before @ after)) @ axes


def plunge(d, hit):
    # n80 云洞处维持原来的穿透速度，出云后改走较高的弧线。
    # 湖前相机松手，星继续掉； n174 后摄影师才纵身追下去。
    n = np.arange(241)
    height = curve([
        (100, 8.55), (114, 7.52), (142, 6.18), (167, 5.04), (180, 4.44),
        (189, 3.71), (198, 2.45), (207, 1.82), (220, 1.55), (233, 1.43), (240, hit[1])
    ])[:, 0]
    path = hit + np.outer(height-hit[1], AXIS)
    d[100:241, 13:16] += ramp(100, 124, n[100:, None]) * (path-d[100:241, 13:16])

    # 前半让云洞斜掠画面。只在破云一瞬越过星核，留出下方大块水面。
    # 后半镜头让到左边留出青花碗，回摇时让星从右肩砸进提梁。
    framing = curve([
        (22, 497.51, 460.25), (27, 474, 501), (38, 402, 537), (60, 195, 586), (74, 251, 653),
        (80, 321, 666), (87, 384, 512), (98, 453, 371), (106, 490, 386),
        (122, 545, 421), (144, 521, 480), (164, 472, 563), (174, 427, 600),
        (181, 395, 617), (190, 474, 638), (201, 590, 666), (207, 560, 682), (213, 505, 700),
        (223, 436, 742), (234, 365, 795), (240, 345, 944)
    ])
    for i, (x, y) in enumerate(framing, 22):
        row = d[i]
        aim(row, row[13:16], x, y)


def recoil(d, play, hit):
    # 原镜头在 251/252 硬切到六米外。这里沿切线踏出一步，反冲带着镜头
    # 往后上方跑。先守住落点，等盖弹起来再放它穿过画心。
    first = d[240]
    retreat = curve([
        (240, *first[:3], first[12]), (242, -.184, 1.36, 1.51, 2375),
        (247, -.30, 1.70, 2.37, 2160), (252, -.43, 2.37, 4.06, 1940),
        (257, -.34, 2.82, 5.55, 1810), (264, -.12, 2.91, 6.40, 1875),
        (274, *play[34, :3], play[34, 12])
    ])
    screen = curve([(240, 345, 944), (243, 368, 986), (249, 378, 876),
                    (254, 350, 910), (261, 341, 946), (274, 360, 950)])
    for i, (pos, xy) in enumerate(zip(retreat, screen)):
        row = d[240+i]
        w = ramp(17, 34, i)
        row[:3] = pos[:3]*(1-w) + play[i, :3]*w
        row[12] = pos[3]*(1-w) + play[i, 12]*w
        roll = np.deg2rad(3.8*ramp(0, 6, i)-6.1*ramp(6, 17, i)+2.3*ramp(17, 31, i))
        c, s = np.cos(roll), np.sin(roll)
        row[3:12] = [c, s, 0., -s, c, 0., 0., 0., 1.]
        aim(row, hit, *(xy*(1-w) + project(play[i], hit)*w))
    d[274:, :13] = play[34:45, :13]
    # 同一焦面跟随竹篾，不能直接复用原硬切的光圈表。
    for i in range(34):
        row = d[240+i]
        center = play[i, 41:44] + play[i, 33:36]*1.045
        depth = (row[:3]-center) @ row[9:12]
        w = ramp(17, 34, i)
        row[44] = depth*(1-w) + row[44]*w
        row[45] = 39 - 15*ramp(2, 17, i)
        row[46] = .44 + .06*ramp(2, 17, i)


def bake(stage):
    rail = np.fromfile(stage / "rail.bin", "<f4").reshape(250, 40)
    play = np.fromfile(stage / "acting/acting.bin", "<f4").reshape(232, 93)
    lens = np.fromfile(stage / "optics.bin", "<f4").reshape(472, 3)
    d = np.zeros((285, 47))
    d[:, :40] = rail[np.minimum(np.arange(285), 249)]
    d[:, 44:] = lens[:285]
    lid = play[:45, 29:45].astype(float).reshape(-1, 4, 4)
    d[240:, 13:16] = HANDLE @ lid[:, :, :3]
    hit = d[240, 13:16].copy()
    plunge(d, hit)
    recoil(d, play, hit)
    origin = d[80, 13:16] - [0, SCALE, 0]
    for n, row in enumerate(d):
        star = row[13:16]
        row[16:18] = project(row, star)
        row[18:20] = unit(project(row, star+AXIS)-row[16:18])
        if 75 <= n <= 95:
            row[29:31] = project(row, d[80, 13:16])
        row[32:35] = (row[:3]-origin)/SCALE
        row[35:38] = (star-origin)/SCALE
        row[38] = (row[32:35]-row[35:38]) @ row[9:12]
        row[40:44] = np.tile(row[16:18], 2)
    # 与运行时在相邻机位间线性采样一致；触梁后余光粘在提梁，不向前拉丝。
    xy = d[:, 16:18]
    half = d[1:240, 46:47]/2
    d[1:240, 40:42] += half*(xy[:239]-xy[1:240])
    d[1:240, 42:44] += half*(xy[2:241]-xy[1:240])
    return d.astype("<f4")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    bake(args.stage).tofile(args.out)
