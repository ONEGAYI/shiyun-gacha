"""把 score 的三维取景框、双铰链和画序交给手机；不烘焙逐帧像素。"""
from graphlib import TopologicalSorter
from itertools import combinations
from math import cos, sin
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import mobile, score


def camera(view):
    """齐次 360×640、左上原点；第三行是正向深度，供纹理网格做透视除法。"""
    a, p, k = view.az, view.pitch, view.mm*10
    right = cos(a), sin(a), 0
    up = -sin(a)*sin(p), cos(a)*sin(p), cos(p)
    depth = -sin(a)*cos(p), cos(a)*cos(p), -sin(p)
    x = [180*d + k*r for d, r in zip(depth, right)]
    y = [320*d - k*u for d, u in zip(depth, up)]
    return [(*axis, -sum(u*v for u, v in zip(view.eye, axis))) for axis in (x, y, depth)]


def cross(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def overlap(a, b):
    """两片凸纸的投影交集。仅按整页中心深度排序会把前尖夹入内盖。"""
    points = [(x, y) for x, y, _ in a]
    sign = 1 if cross(*b[:3]) > 0 else -1
    for i, end in enumerate(b):
        before = b[i-1]
        cut = []
        for j, here in enumerate(points):
            last = points[j-1]
            u, v = sign*cross(before, end, last), sign*cross(before, end, here)
            if (u < 0) != (v < 0):
                cut.append(tuple(x+(y-x)*u/(u-v) for x, y in zip(last, here)))
            if v >= 0:
                cut.append(here)
        points = cut
    return points


def inverse_depth(q, point):
    a, b, c = q[:3]
    return (cross(b,c,point)/a[2] + cross(c,a,point)/b[2] + cross(a,b,point)/c[2]) / cross(a,b,c)


def stack(quads):
    # 实物不相交；重叠区任选一条视线即可确定这一对的局部前后。
    order = TopologicalSorter({i: [] for i in range(len(quads))})
    for i, j in combinations(range(len(quads)), 2):
        a, b = quads[i], quads[j]
        cut = overlap(a, b)
        if not cut:
            continue
        mid = tuple(sum(axis)/len(axis) for axis in zip(*cut))
        if inverse_depth(a, mid) < inverse_depth(b, mid):
            order.add(j, i)
        else:
            order.add(i, j)
    return list(order.static_order())


def shot(f):
    axes = camera(score.camera(f))
    bed = score.bed(f)

    def project(x, y, z):
        u, v, d = (a*x + b*y + c*(z+bed) + e for a, b, c, e in axes)
        return u/d, v/d, d

    quads = []
    for lid in (False, True):
        for i in range(4):
            p = score.page(i, f)
            quads.append([project(*p.at(x, y, lid=lid)) for x, y in p.outline(lid)])
    r = 9.91
    quads.append([project(x, y, .06) for x, y in ((-r,r), (r,r), (r,-r), (-r,-r))])
    return [*(v for row in axes for v in row), *(v for q in quads for pt in q for v in pt),
            *stack(quads), bed]


def write(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'rail.bin').write_bytes(mobile.rail())
    with (folder/'hinges.bin').open('wb') as out:
        for f in range(score.COUNT):
            out.write(struct.pack('<130f', *shot(f)))


if __name__ == '__main__':
    write(Path(sys.argv[1]))
