"""《早雀打滑》外景画层。把原画笔触贴回摄影表里的花窗、石台及粉壁。"""
from math import ceil, cos, radians, sin

import cv2
import numpy as np

import lens


def _byte(a):
    return np.clip(a, 0, 255).astype(np.uint8)


def _bgra(image, alpha=None):
    """预乘后再作透视采样，花孔内缘不会漏出底色。"""
    if alpha is None:
        return cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
    return np.dstack((_byte(image * (alpha[..., None] / 255.)), alpha))


def projection(t, origin, right, down):
    """左上、右上、左下的齐次屏幕坐标。原片和手机导出共用同一透视。"""
    eye, look, side, up, mm = lens.basis(t)
    rays = np.array([origin, right, down]) - eye
    w, h = lens.W, lens.H
    q = rays @ np.array([side, up, look]).T
    q[:, :2] = q[:, :2] * (w*mm/36, -w*mm/36) + q[:, 2:] * (w/2, h/2)
    return q


def _put(im, t, tex, origin, right, down):
    """只采样落入画幅的区域。"""
    w, h = lens.W, lens.H
    q = projection(t, origin, right, down)
    corners = np.vstack((q, q[1] + q[2] - q[0]))
    if corners[:, 2].max() <= 0:
        return
    x, y, r, b = 0, 0, w, h
    if corners[:, 2].min() > .01:
        xy = corners[:, :2] / corners[:, 2:]
        x, y = np.maximum(0, np.floor(xy.min(0)) - 1).astype(int)
        r, b = np.minimum((w, h), np.ceil(xy.max(0)) + 2).astype(int)
        if x >= r or y >= b:
            return
    q[:, :2] -= q[:, 2:] * (x, y)
    v, u = tex.shape[:2]
    matrix = np.column_stack(((q[1]-q[0]) / (u-1), (q[2]-q[0]) / (v-1), q[0]))
    layer = cv2.warpPerspective(tex, matrix, (r-x, b-y))
    dest = im[y:b, x:r]
    clear = cv2.cvtColor(255 - layer[..., 3], cv2.COLOR_GRAY2BGR)
    cv2.multiply(dest, clear, dest, scale=1/255.)
    cv2.add(dest, layer[..., :3], dest)


def _cut(image, points, w, h):
    # 坐标来自 540×960 审片画幅；始终从 941×1672 的原笔触采样。
    src = np.float32(points) * np.float32((941/540, 1672/960))
    dst = np.float32([(0, 0), (w-1, 0), (w-1, h-1), (0, h-1)])
    return cv2.warpPerspective(image, cv2.getPerspectiveTransform(src, dst), (w, h))


def _wash(tile, w, h, seed, stretch=(4, 3)):
    """把局部笔触连成底色，低频位移打破接缝的镜像对称。"""
    rng = np.random.default_rng(seed)
    drift = cv2.resize(rng.normal(size=(7, 19, 2)).astype(np.float32),
                       (w, h), interpolation=cv2.INTER_CUBIC)
    drift[..., 0] = drift[..., 0]*stretch[0] + np.arange(w)
    drift[..., 1] = drift[..., 1]*stretch[1] + np.arange(h)[:, None]
    return cv2.remap(tile, drift, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _carving(wood, mask):
    # 木纹里已有断续的金线。只在向光的棱上再提一道边，背光面留深栗色。
    soft = cv2.GaussianBlur(mask, (0, 0), 2.1)
    ridge = .13*cv2.Sobel(soft, cv2.CV_32F, 1, 0) + .19*cv2.Sobel(soft, cv2.CV_32F, 0, 1)
    highlight = np.maximum(ridge, 0)[..., None]
    return _byte(wood + highlight*(.50, .97, 1.7) + np.minimum(ridge, 0)[..., None]*.56)


def _sash(timber, phase):
    """一扇宽 32、高 70。原画 A 中缝左侧通长立梃，顺纹取竖料、转九十度作横料。"""
    scale = 26
    w, h = 32*scale, 70*scale
    strip = _wash(timber, w, h, phase, (1.6, 9))
    cross = _wash(cv2.rotate(timber, cv2.ROTATE_90_CLOCKWISE), w, h, phase+1, (7, 1.2))
    x = np.arange(w, dtype=np.float32)/scale - 16
    z = 70 - np.arange(h, dtype=np.float32)[:, None]/scale
    u = np.abs(x)
    v = np.minimum(abs(z - 22), abs(z - 48))
    # 与 garden.py 同心的四个圆瓣，中心留空；沿短棂只接到瓣尖。
    dz = v / 1.12
    radius = np.sqrt(u*u + dz*dz + 2.86**2 - 5.72*np.maximum(u, dz))
    flower = (radius >= 3.02) & (radius <= 4.1)
    rails = ((abs(v - 8.25) < .66) | ((v < .565) & (u > 6.72)) |
             (z <= 3.68) | (z >= 66.32)) & (u < 13.52)
    uprights = (u >= 13.16) | ((v >= 8.91) & (abs(u - 6.8) < .515))
    shape = (flower | rails | uprights) & (u <= 15.92) & (z >= .24) & (z <= 69.76)
    mask = cv2.GaussianBlur(shape.astype(np.uint8)*255, (3, 3), .58)
    strip[rails] = cross[rails]
    strip[flower] = cv2.addWeighted(strip, .50, cross, .50, 8)[flower]
    edge = (u > 13.15) & (u < 13.52)
    strip[:, edge] = _byte(strip[:, edge]*.65)
    wood = _carving(_byte(strip * (.78 + .22*np.minimum(1., z/17))[..., None]), mask)
    # 斜看时能见到镂空侧壁和扇口端面，转过侧面时不靠压扁正面来假装厚度。
    end = _bgra(_byte(cv2.resize(wood[:, 3:64], (50, h))*.73))
    return _bgra(wood, mask), _bgra(_byte(wood*.60), mask), end


def _turn(im, t, painted, sign, angle, put):
    face, recess, end = painted
    a = radians(angle)
    ca, sa = cos(a), sin(a)

    def p(u, y, z):
        return sign*(32-u*ca-y*sa), -u*sa+y*ca, z

    eye = lens.lens(t)[0]
    along = (32-sign*eye[0])*ca - eye[1]*sa
    normal = (32-sign*eye[0])*sa + eye[1]*ca
    # 转到近乎侧视时，按视线在局部木料上的斜率加密侧壁，避免栅栏状漏光。
    near = -1 if normal < 0 else 1
    count = min(36, ceil(2.15*max(abs(along), 70-eye[2])/max(1., abs(normal))))
    for i in range(count+1):
        y = near*(1.7*i/count - .85)
        put(im, t, face if i == count else recess, p(0, y, 70), p(32, y, 70), p(0, y, 0))
    if along > 31.92:
        put(im, t, end, p(31.92, -1, 69.76), p(31.92, 1, 69.76), p(31.92, -1, .24))


def _plaster(b):
    # B 最右侧和下缘的白墙、晨光斑，避开倒挂的翅尾、银杏与水珠。
    field = _cut(b, [(465, 568), (539, 568), (539, 937), (465, 937)], 250, 930)
    wash = _cut(b, [(118, 834), (271, 834), (271, 956), (118, 956)], 540, 437)
    wall = cv2.addWeighted(_wash(field, 2240, 1240, 25, (31, 45)), .58,
                           _wash(wash, 2240, 1240, 28, (50, 21)), .42, 0)
    y = np.arange(1240, dtype=np.float32)[:, None, None]
    return _bgra(_byte(wall*(1 - .50*np.exp(-y/68) - .18*np.exp(-y/220))))


def _jamb(timber, wall):
    frame = cv2.resize(wall[..., :3], (2240, 1600))
    timber = _wash(timber, 2240, 1600, 15)
    mask = np.zeros(frame.shape[:2], np.uint8)
    cv2.rectangle(mask, (380, 80), (1860, 1599), 255, -1)
    cv2.rectangle(mask, (480, 200), (1760, 1599), 0, -1)
    carved = _carving(timber, mask)
    frame[mask > 0] = carved[mask > 0]
    outside = np.full_like(mask, 255)
    cv2.rectangle(outside, (480, 200), (1760, 1599), 0, -1)
    return _bgra(frame, outside)


def _stone(a, b, c):
    # A 上沿的水珠与反光、C 风起处的天光。只取石面，分开台顶和立面。
    sunny = _cut(a, [(272, 716), (535, 768), (535, 930), (272, 832)], 561, 180)
    # C 的爪尖伸到 x≈119；左侧从 132 起，保持在爪尖与帘边之间。
    cool = _cut(c, [(132, 807), (409, 859), (409, 952), (132, 901)], 610, 180)
    top = _wash(cool, 2200, 240, 4, (31, 5))
    # 把两种水光在不规则边缘收拢，中央保留水珠的原笔。
    y, x = np.ogrid[-93:87, -280:281]
    blend = np.clip((1 - (y/86)**2 - (x/278)**2)*3, 0, 1)[..., None]
    top[60:, 933:1494] = _byte(sunny * blend + top[60:, 933:1494]*(1-blend))
    front = _cut(b, [(354, 278), (538, 232), (538, 297), (354, 335)], 392, 106)
    lit = _cut(a, [(172, 817), (366, 886), (366, 956), (172, 881)], 422, 106)
    face = cv2.addWeighted(_wash(front, 2200, 106, 13), .55,
                           _wash(lit, 2200, 106, 16), .45, 0)
    v = np.arange(106, dtype=np.float32)[:, None, None]
    face = _byte(face*(1.02 - .28*(v/106)**4) + np.exp(-v/3)*(28, 66, 109))
    return top, _bgra(face), _bgra(_byte(face*.57))


def wet_light(w, h, angles):
    # 门底的软接触影随窗扇沿石面打开，不留固定暗边。
    x = np.linspace(-44, 44, w, dtype=np.float32)
    y = np.linspace(4, -16, h, dtype=np.float32)[:, None]
    distance = np.inf
    for s, angle in zip((-1, 1), angles):
        a = radians(angle)
        u = np.clip((32-s*x)*cos(a) - y*sin(a), 0, 32)
        distance = np.minimum(distance, (32-s*x - u*cos(a))**2 + (y + u*sin(a))**2)
    return 1 - .37*np.exp(-distance/6)


def _wet(top, angles):
    shadow = wet_light(top.shape[1], top.shape[0], angles)
    return _bgra(_byte(top * shadow[..., None]))


def _leaves(a):
    branch = _cut(a, [(0, 0), (152, 0), (152, 194), (0, 194)], 266, 338)
    b, g, r = cv2.split(branch.astype(np.float32))
    alpha = _byte(np.minimum(np.clip((179-r)*.030, 0, 1), np.clip((g-b-5)*.09, 0, 1))*255)
    return _bgra(branch, cv2.GaussianBlur(alpha, (3, 3), .6))


def _dew(a):
    bead = _cut(a, [(285, 735), (328, 735), (328, 756), (285, 756)], 76, 38)
    mask = np.zeros(bead.shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, np.int32([(2, 25), (5, 14), (17, 5), (33, 1), (52, 2),
                                       (68, 11), (74, 25), (66, 32), (23, 35), (4, 31)]), 255)
    return _bgra(bead, cv2.GaussianBlur(mask, (7, 7), 1.7))


def pieces(art):
    cv2.setNumThreads(1)
    a, b, c, _ = art
    timber = _cut(a, [(363, 2), (393, 2), (393, 378), (363, 378)], 68, 750)
    wall = _plaster(b)
    jamb = _jamb(timber, wall)
    top, front, underside = _stone(a, b, c)
    sashes = (_sash(timber, 6), _sash(timber, 11))
    leaves = _leaves(a)
    bead = _dew(a)
    return wall, jamb, top, front, underside, sashes, leaves, bead


def build(art):
    return animate(*pieces(art))


def animate(wall, jamb, top, front, underside, sashes, leaves, bead, *, put=_put, wet=_wet):

    def paint(im, t):
        eye = lens.lens(t)[0]
        if eye[1] >= 0:
            return
        angles = lens.opening(t)
        if eye[1] < -32:
            put(im, t, wall, (-56, -10, -4), (56, -10, -4), (-56, -10, -66))
            put(im, t, jamb, (-56, 0, 80), (56, 0, 80), (-56, 0, 0))
        if eye[2] > 0:
            put(im, t, wet(top, angles), (-44, 4, 0), (44, 4, 0), (-44, -16, 0))
            if eye[1] < -16:
                for x, y, r in ((-17, -8, .31), (-13, -13, .44), (-12, -12.7, .12),
                                (4.6, -9.3, .54), (5.6, -9.8, .18), (7, -6, .26), (13, -7, .45)):
                    put(im, t, bead, (x-r, y, r*.81), (x+r, y, r*.81), (x-r, y, -.045))
        # 仰拍时石沿遮挡下框；起风后的俯拍则是窗扇飞出台沿，遮住石面。
        def windows():
            for sash, sign, angle in zip(sashes, (-1, 1), angles):
                _turn(im, t, sash, sign, angle, put)

        if eye[2] <= 0:
            windows()
        if eye[2] < -4:
            put(im, t, underside, (-44, -16, -4), (44, -16, -4), (-44, -10, -4))
        if eye[1] < -16:
            put(im, t, front, (-44, -16, 0), (44, -16, 0), (-44, -16, -4))
        if eye[2] > 0 and eye[1] < -34:
            windows()
        if eye[1] < -36:
            dx = .45*sin(2.4*t) + 1.6*lens.pulse(t, 4.95, 5.85, 6.72)
            put(im, t, leaves, (-24, -35, 53), (-3, -35, 53), (-24+dx, -35, 27))

    return paint
