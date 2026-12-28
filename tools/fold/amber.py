"""折夜成席 · 金箔从天上落进蜜蜡；原来的碎片从纸翼上方绕回碗足之下。"""
from math import atan2, hypot, pi, sin, tau
from random import Random

from mathutils import Vector

from tools.fold.amber_gold import CUTS, Inks, PAPER, RING, SEAT, annulus, moon_parts, polar, surface, wax_part
from tools.fold.clay import empty, mesh
from tools.fold.score import CHINA, PRESS, SLAP, bed, moon, pulse, ramp


# 盖上与底纸上的朝向随两次真实机位变化，开口都在右上。中间两路贴左右翼绕碗。
LOCK, REST = .46, -.32
LID, CREST = 8.64, 9.04
WIND = (.25, 1.31, 2.31, 2.89, 3.37, 3.91, 5.70, 6.14)


def key(o, f):
    for k in ('location', 'rotation_euler', 'scale'):
        o.keyframe_insert(k, frame=f+1)


def press(o, center, wax, m, f):
    if wax:
        s = ramp(f, PRESS-2, PRESS+.54) + .062*pulse(f, PRESS, PRESS+2, PRESS+7)
        z = LID - PAPER
        angle = LOCK
        tilt = 0.
        thickness = ramp(f, PRESS-2, PRESS)
    else:
        s = m.size / 1.24
        z = 0.
        angle = m.turn + (LOCK-.23)*ramp(f, 110, PRESS)
        tilt = m.tilt
        thickness = s
    o.rotation_euler = (tilt, 0, angle)
    p = o.rotation_euler.to_matrix() @ Vector((*center, 0))
    o.location = (p.x*s, p.y*s, z+p.z*s)
    o.scale = s, s, thickness


def current(f, i, delay, r, a, start, side):
    # 封口竖着松开，先越过前后尖角，再乘两张内盖的上升气流摊向两侧。
    # 翼尖约 18.5 cm；俯冲时仍守在碗沿以外，到纸扑平才沿纸面回流。
    crack = pulse(f, 163, 172, 184)
    loose = ramp(f, 166+2*delay, 176+delay)
    open_out = ramp(f, 172+delay, 196)
    air = ramp(f, 165.7+2.3*delay, 179+1.9*delay)
    fall = ramp(f, 189+delay, SLAP+1)
    radius = r + (.85+3.1*delay)*loose
    radius += (11.37 + 1.65*delay + side - radius)*open_out
    angle = a + LOCK + (WIND[i] - a - LOCK + side*.27)*ramp(f, 169, 187)
    angle += (.10 + .11*side)*pulse(f, 175, 190, SLAP)
    # 一道主裂先错开两半，再由弧线分叉扯出小块，避免所有碎片等距放射。
    if crack:
        x, y = polar(radius, angle)
        shift = (-1 if 1 <= i <= 4 else 1)*1.33*crack**2
        x, y = x+shift, y-.26*shift
        radius = hypot(x, y)
        angle += (atan2(y, x)-angle+pi) % tau - pi
    high = 21.7 + 2.95*delay + .82*side
    altitude = start + .38*delay*loose
    altitude += (high-altitude)*air
    altitude += (1.53 + .44*delay - altitude)*fall
    return radius, angle, altitude


def carry(o, i, center, wax, f):
    x, y = center
    r, a = hypot(x, y), atan2(y, x) % tau
    delay = (.09, .67, .31, .91, .08, .28, .74, .51)[i]
    start = LID if wax else CREST
    radius, angle, h = current(f, i, delay, r, a, start, -.44 if wax else .60)
    # 碗离纸约 3 cm 后才钻向脚下。碎弦归位，金线合拢，最后四芒星嵌入缺口。
    end = 218 if not wax and i == 0 else 212+i%4+(2 if wax else 0)
    # 细金弧要先越过承力的纸脊，留最后一帧沿法向压到纸面。
    home = ramp(f, SLAP+3+delay, end-1 if wax else end)
    settle = ramp(f, end-5, end)
    radius += ((RING if wax else r*1.14)-radius)*home
    angle += (a+REST-angle)*home
    h += (PAPER-h)*settle
    o.location = (*polar(radius, angle), h-(PAPER if wax else CREST))
    spin = .26*ramp(f, 168+delay, 179+4*delay) + .74*ramp(f, 171, end-3)
    flip = tau*spin*(1 if i%3 else -1)
    roll = (.27+delay)*sin(spin*pi)
    o.rotation_euler = (flip+roll, (1 if wax else -1)*flip + roll*sin(11*i),
                        LOCK + (REST-LOCK)*home + flip*(1 if wax else -1))
    if wax:
        o.scale = 1., 1., 1.
        keys = o.data.shape_keys.key_blocks
        keys['卷箔'].value = ramp(f, 169+delay, 180+3*delay)
        keys['压痕'].value = settle
        for k in ('卷箔', '压痕'):
            keys[k].keyframe_insert('value', frame=f+1)
    else:
        fold = ramp(f, 173, 186) - settle
        o.scale = (1-.61*fold+.14*settle, 1-.53*fold+.14*settle, 1-.38*fold-.81*settle)


def shavings(inks):
    # 从蜡边剥落的更小的箔屑。对折的脊线翻到光里，只短短地亮一下。
    rng = Random(30139)
    for k in range(15):
        pts = [(-.19, -.18, 0), (-.03, -.57, .09), (.18, -.24, .02),
               (.10, .23, .04), (-.04, .51, .12), (-.21, .14, -.03)]
        o = mesh('碎金', None, pts, [(0, 1, 4, 5), (1, 2, 3, 4)], [inks.line, inks.edge])
        o.data.polygons[1].material_index = 1
        yield o, k%len(WIND), rng.random(), rng.uniform(-1., 1.), rng.random()


def flick(o, i, u, v, w, f):
    r, a, z = current(f, i, u, 3.21, CUTS[i]+.2+.19*v, 9.16, v)
    # 拍桌把极轻的余箔翻向两边；留下几片陪碗到顶，随后飘出取景框。
    gust = ramp(f, SLAP-1, 220+3*u)
    drift = ramp(f, 210+8*w, 239)
    x, y = polar(r+2.64*w*ramp(f, 176, 193), a+.28*v*ramp(f, 174, 191))
    near = ramp(-y, 6, 11)*gust
    x += (1 if x > 0 else -1)*(1.3*gust+19*drift+4.2*near)
    y += 3.6*near
    z += gust*(5.1+7.8*w) - drift*(3.1+4.9*w)
    o.location = x, y, z + bed(f)
    o.rotation_euler = (v + f*(.21+.14*u), .17*f+6*w, a + .23*f)
    size = (.34+.62*w)*ramp(f, 168+2*u, 173)
    o.scale = (size,)*3
    key(o, f)


def reflect(inks, f):
    pressure = pulse(f, CHINA-2, CHINA, CHINA+6)
    hot = pulse(f, 163, 168, 178)
    release = ramp(f, 169, 184) - ramp(f, 207, 216)
    meet = pulse(f, 212, 218, 229)
    inks.stain.default_value = ramp(f, 206, 219)
    inks.stain.keyframe_insert('default_value', frame=f+1)
    for m, value in [
            (inks.moon, 3.34 - 2.14*ramp(f, 118, 146) + 1.7*hot + 1.4*release
             + .61*meet - .84*ramp(f, 205, 221)),
            (inks.line, .65 + .83*hot + 1.65*release + .24*meet - .31*ramp(f, 206, 222)),
            (inks.crack, .11 + 6.4*hot + .6*release),
            (inks.cut, .11 + 4.2*hot + 1.17*release),
            (inks.light, .43 + .82*hot + 1.3*release),
            (inks.press, .58*pressure)]:
        strength = surface(m)['Emission Strength']
        strength.default_value = value
        strength.keyframe_insert('default_value', frame=f+1)


def bind():
    inks = Inks()
    anchor = empty('月牙')
    support = annulus(inks)
    trace = empty('月痕', support)
    trace.location.z = PAPER - SEAT
    leaves = list(moon_parts(anchor, inks))
    wax = [wax_part(trace, inks, i) for i in range(len(CUTS)-1)]
    flakes = list(shavings(inks))

    def animate(f):
        m = moon(f)
        anchor.location = m.xyz
        anchor.keyframe_insert('location', frame=f+1)
        support.location.z = bed(f) + SEAT
        support.keyframe_insert('location', index=2, frame=f+1)
        if 131 <= f <= 137:
            support.scale = (ramp(f, 131, 137),)*3
            support.keyframe_insert('scale', frame=f+1)
        if f <= 218:
            for group, is_wax in ((leaves, False), (wax, True)):
                if is_wax and f < PRESS-2:
                    continue
                for o, i, center in group:
                    if f < 164:
                        press(o, center, is_wax, m, f)
                    else:
                        carry(o, i, center, is_wax, f)
                    key(o, f)
        if 167 <= f <= 239:
            for flake in flakes:
                flick(*flake, f)
        if f == 0 or 118 <= f <= 245:
            reflect(inks, f)
    return animate
