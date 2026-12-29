"""成盘、烘焙后，按手机画面精度压缩；交给原有 TR01 打包器写出。"""
import numpy as np


def _areas(p, f):
    # 与打包后的校验口径相同：先写 float32，再用双精度判面。
    a, b, c = p.astype('<f4').astype(float)[f].transpose(1, 0, 2)
    return np.cross(b-a, c-a)


def _round_positions(p, f, scale):
    lo, hi = p.min(axis=0), p.max(axis=0)
    cells = np.rint(p.astype('<f4') * scale)
    rounded = np.clip(cells / scale, lo, hi)
    extreme = (p == lo) | (p == hi)
    rounded[extreme] = p[extreme]
    # 同格点都留原位：既照顾硬边/UV 拆点，也不把紧邻的描边吸附到杯身上。
    # 足圈不能因取整而变径或移到桌面下。
    _, ids, counts = np.unique(cells, axis=0, return_inverse=True, return_counts=True)
    fixed = (counts[ids] > 1) | (p[:, 1] <= .00001 + .5/scale)
    rounded[fixed] = p[fixed]

    # 包子收褶里有比步长还窄的三角形。面积向量变化超过 10% 就整面保留原精度，
    # 并复查共点的邻面。每轮只增加固定点，最终夹角 < 6°，不会翻面或压成线。
    before = _areas(p, f)
    limit = .01 * (before**2).sum(axis=1)
    while True:
        bad = ((_areas(rounded, f) - before)**2).sum(axis=1) > limit
        if not bad.any():
            break
        fixed[f[bad]] = True
        rounded[fixed] = p[fixed]
    p[:] = rounded
    fixed[p.argmin(axis=0)] = True
    fixed[p.argmax(axis=0)] = True
    return fixed


def _rings(f, fixed, level):
    # 配方大多是四边形对角剖分。前两档只取规则六邻域；三档兼顾不规则的面扇。
    low, high = (4, 10) if level == 3 else (6, 6)
    fans = [{} for _ in fixed]
    for a, b, c in f.tolist():
        fans[a][b] = c
        fans[b][c] = a
        fans[c][a] = b
    degree = np.bincount(f.ravel(), minlength=len(fixed))
    ring = np.full((len(fixed), high), -1, dtype=np.int32)
    for i in np.flatnonzero(~fixed & (degree >= low) & (degree <= high)):
        # 必须沿有向边恰好走完一个闭环，不能是两簇仅在 i 相接的面。
        fan = fans[i]
        start = j = next(iter(fan))
        cycle = []
        while j in fan:
            cycle.append(j)
            j = fan.pop(j)
        if len(cycle) == degree[i] and j == start:
            ring[i, :len(cycle)] = cycle
    return ring, degree


def _safe(v, p, src, dst, arc, level):
    # 收缩后剩下的面以 dst 为顶点，依次连接 arc 上的邻点。
    rim = p[arc]
    before, after = (np.cross(rim[:, :-1]-p[i, None], rim[:, 1:]-p[i, None])
                     for i in (src, dst))
    area, changed = (np.linalg.norm(x, axis=2) for x in (before, after))
    turn = (before * after).sum(axis=2)
    delta = p[src, None] - p[dst, None]
    drift = np.abs((before * delta).sum(axis=2))
    # 防止翻面、挤扁和跨褶。第三档合并承影面时，新边仍须符合 refine_tops 的上限。
    tilt, offset = (.95, .0015) if level == 3 else (.985, .00025 * level)
    safe = ((turn > tilt * area * changed) & (changed > .25 * area)
            & (drift <= offset * np.minimum(area, changed))).all(axis=1)
    if level == 3:
        safe &= (np.linalg.norm(rim[:, 1:-1]-p[dst, None], axis=2) <= .045).all(axis=1)

    # 即使短边两端同色，邻面的插值也可能抹掉亮线。沿原顶点法线投到新面扇，
    # 用投影面积比求重心坐标，检查删点处的几何、法线、颜色和接触影能否重现。
    axis = v[src, None, 3:6]
    total = (after * axis).sum(axis=2)
    a = (before * axis).sum(axis=2)
    b = (np.cross(delta, rim[:, 1:]-p[dst, None]) * axis).sum(axis=2)
    parts = np.stack([a, b, total-a-b], axis=2)
    inside = (parts >= 0.).all(axis=2) & (total > 0.)
    row, face = np.arange(len(src)), inside.argmax(axis=1)
    hit = inside[row, face]
    weights = parts[row, face] / np.where(hit, total[row, face], 1.)[:, None]
    ids = np.column_stack([dst, arc[row, face], arc[row, face+1]])
    error = np.abs((weights[:, :, None] * v[ids, :11]).sum(axis=1) - v[src, :11])
    return (safe & hit & (np.linalg.norm(error[:, :3], axis=1) < .00025 * level)
            & (np.linalg.norm(error[:, 3:6], axis=1) < .027 * level)
            & (error[:, 6:11].max(axis=1) < .01 * level))


def _collapse(v, f, fixed, level):
    # 逐点标记的馄饨/烧卖薄皮不能降采样。前两档完整保留 refine_tops 的承影面。
    fixed |= v[:, 13] == 1.
    if level < 3:
        fixed |= (v[:, 11] == 0.) & (v[:, 4] > .8)
    for channel in (9, 11, 13):
        fixed[f[np.ptp(v[f, channel], axis=1) != 0.]] = True
    # 薄片折返处相邻的顶点法线可能很相似，但与实际几何面几乎垂直。
    normals = _areas(v[:, :3], f)
    alignment = (normals[:, None] * v[f, 3:6]).sum(axis=2)
    fixed[f[alignment < .75 * np.linalg.norm(normals, axis=1)[:, None]]] = True
    ring, degree = _rings(f, fixed, level)
    src, side = np.nonzero((ring >= 0) & (ring[ring, 0] >= 0))
    dst = ring[src, side]
    p = v[:, :3].astype('<f4').astype(float)
    span = np.linalg.norm(p[src]-p[dst], axis=1)
    align = (v[src, 3:6] * v[dst, 3:6]).sum(axis=1)
    tint = np.abs(v[src, 6:9]-v[dst, 6:9]).max(axis=1)
    shade = np.abs(v[src, 10]-v[dst, 10])
    length, cosine, tone = ((.04, .84, .09) if level == 3
                            else (.016 * level, 1. - .01 * level**2, .02 * level))
    ok = (span < length) & (align > cosine) & (tint < tone) & (shade < tone)
    src, side, dst, span = (x[ok] for x in (src, side, dst, span))

    # 共边两侧的第三点应是仅有的共同邻点，否则会把不同的边粘在一起。
    allowed = np.zeros(len(src), bool)
    for size in np.unique(degree[src]):
        candidates = np.flatnonzero(degree[src] == size)
        for first in range(0, len(candidates), 8192):
            k = candidates[first:first+8192]
            arc = ring[src[k, None], (side[k, None] + np.arange(1, size)) % size]
            linked = (arc[:, :, None] == ring[dst[k], None, :]).sum(axis=(1, 2)) == 2
            allowed[k] = linked & _safe(v, p, src[k], dst[k], arc, level)
    pick = np.flatnonzero(allowed)

    # 最短边优先，等长时按原顶点顺序。锁住删点的邻居，每面至多改一个角。
    # 三档允许共享保留点，但不能重复创建一条边。
    target = np.arange(len(v))
    added = set()
    for k in pick[np.argsort(span[pick], kind='stable')]:
        a, b = src[k], dst[k]
        if fixed[a] or (level < 3 and fixed[b]):
            continue
        neighbors = ring[a, :degree[a]]
        if level == 3:
            cycle = neighbors.tolist()
            j = side[k]
            fresh = [(min(b, i), max(b, i)) for i in (cycle+cycle)[j+2:j+len(cycle)-1]]
            if not added.isdisjoint(fresh):
                continue
            added.update(fresh)
        else:
            fixed[ring[b]] = True
        target[a] = b
        fixed[a] = True
        fixed[neighbors] = True
    keep = target == np.arange(len(v))
    faces = target[f]
    faces = faces[(faces != np.roll(faces, 1, axis=1)).all(axis=1)]
    return v[keep], (np.cumsum(keep)[faces]-1).astype(f.dtype)


def compact(v, f, *, textured=False, level=1):
    """返回新顶点和三角面。1 优先保真；2 降一档精度；3 保留二档精度，进一步减面。"""
    if level not in (1, 2, 3):
        raise ValueError("压缩档位应为 1、2 或 3")
    v, f = v.copy(), f.copy()
    precision = min(level, 2)
    fixed = _round_positions(v[:, :3], f, 16384 // precision)
    if not textured and not (v[:, 12] >= 0.).any():
        v, f = _collapse(v, f, fixed, level)
    # 二进制网格让写出的 float32 有共同的低位，便于 ZIP 压缩。
    # 只处理 sRGB、环境可见度；粗糙度、惯性和 UV/面皮权重原样保留。
    scale = 256 // precision
    v[:, 6:9] = np.rint(v[:, 6:9] * scale) / scale
    v[:, 10] = np.rint(v[:, 10] * scale) / scale

    # 只量化较小的两轴，从单位球还原最大分量，避免三轴归一化后丢掉共同低位。
    normal = v[:, 3:6].astype(float)
    major = np.arange(len(v)), np.abs(normal).argmax(axis=1)
    scale = 512 // precision
    rounded = np.rint(normal * scale) / scale
    rounded[major] = 0.
    rounded[major] = np.copysign(np.sqrt(1. - (rounded**2).sum(axis=1)), normal[major])
    v[:, 3:6] = rounded
    return v, f
