"""铁板烤冷面。面条压成一张宽片，裹蛋卷肠再斜切；尺寸为厘米。"""

from math import copysign, cos, pi, sin, tau
from random import Random

from kitchen import Kitchen


def _profile(i, t, phase):
    """从内襟顺时针绕一圈。x、z 是面片中线，法向给出厚度方向。"""
    if i <= 18:
        return -1.27+2.54*i/18, 1.92-.2*max(0., 1-i/6)**2, 0., 1.
    if i < 30:
        a = pi*(i-18)/12
        return 1.27+.85*sin(a), 1.01+.91*cos(a), sin(a), cos(a)
    if i <= 36:
        return 1.27-2.54*(i-30)/6, .1, 0., -1.
    if i <= 50:
        a = pi*(i-36)/14
        return -1.27-.92*sin(a), 1.155-1.055*cos(a), -sin(a), -cos(a)
    # 外襟搭上来，铲子掀过的一边不再贴平。
    f = (i-50)/14
    end = .47+.27*sin(2*t+phase)+.24*t+.12*sin(6*t+phase)
    return -1.27+(1.27+end)*f, 2.21+(.12+.12*cos(4*t-phase))*f**5, 0., 1.


def _griddle(k, i, x, t, phase, outer):
    """蛋液在铁板上凝成片；酱刷到面脊上，沟里和翘边处颜色更深。"""
    heat = (.47*sin(3.5*x+2*t+phase)+.34*cos(7*t-1.8*x+phase)
            + .26*sin(5*x-9*t)+.17*cos(17*t+i))
    crumb = k.mix("ffd477", "b74610", .44+.68*heat+.14*(i % 2))
    if not outer:
        return crumb
    sauce = k.mix("ff9c24", "c02d06", .72+.82*heat-.22*(i % 2))
    stain = sin(1.87*x-1.95*t+phase)+.41*cos(3.2*x+5*t-phase)+.27*sin(10*t+3*i)
    egg = k.mix("fff1be", "ffba14", .41+.63*sin(2.7*x+3*t+phase))
    glaze = k.mix(sauce, egg, (stain-.25)*1.5)
    sear = (.23-.21*(i % 2)+.75*heat+.35*(i >= 63)
            + .57*max(0., cos(11*i+12*t+phase))**9)
    charred = k.mix(glaze, "581905", sear)
    return k.mix(charred, crumb, .55*abs(t)**25)


def _sheet(k, bend, phase):
    # v 沿面纹走完外侧，绕过切口从内侧回来，两端在薄边焊合。
    rows = (-1, -.939, -.69, -.36, 0., .35, .69, .94, 1.)
    colors, top = {}, {}

    def point(u, v):
        i, j = round(u*64), round(v*2*len(rows))
        outer = j < len(rows)
        t = rows[j if outer else 2*len(rows)-1-j]
        x, z, dx, dz = _profile(i, t, phase)
        # 连在一起的面条有油亮的脊，压扁的底面则不留起伏。
        ridge = i % 2
        d = .1 if outer else -.1
        if outer and not 29 <= i <= 37:
            d += (.078*ridge-.037)*(.78+.22*cos(3*t+i+phase))
        if i in (0, 64):
            d = 0.
        p = bend(x+d*dx, t, z+d*dz)
        if outer and (i >= 49 or 15 <= i <= 20):
            top[i, j] = p
        colors[p] = _griddle(k, i, x, t, phase, outer or i == 64)
        return p

    k.grid("酱烤冷面片", 64, 2*len(rows), point, lambda *p: colors[p],
           wrap_u=False, wrap_v=True, rough=.25)
    return top


def _egg(k, bend, phase):
    """蛋液凝成不等厚的衬里，沾在面片内侧，切口有掀起的蛋白和碎蛋黄。"""
    colors = {}

    def point(u, v):
        a = tau*u
        j = round(v*6)
        outside = j < 3
        t = (-1., -.74, .92, .89, -.35, -1.035)[j]
        wave = sin(7*a+phase)+.47*cos(11*a-phase)
        t += (.086*wave-.055)*max(0., -t)**5
        w, h = (2., .815) if outside else (1.68, .57+.05*wave)
        x = w*copysign(abs(sin(a))**.69, sin(a))
        z = 1.01+h*copysign(abs(cos(a))**.68, cos(a))
        z -= .12*max(0., -x-.45)*max(0., cos(a))
        p = bend(x, t, z)
        egg = k.mix("fff8c5", "ffb40d", .7+.5*sin(5*a+phase)+.5*wave)
        colors[p] = k.mix(egg, "b6410d", .44*wave+.32*outside-.39)
        return p

    k.grid("摊鸡蛋", 26, 6, point, lambda *p: colors[p], wrap_v=True, rough=.4)


def _core(k, bend, phase, side):
    """剖开的烤肠偏在一侧，肠衣焦红，肉芯仍是浅粉色。"""
    colors = {}
    face = -1.11-.094*sin(1.73*phase)
    cut = ((0., face), (.58, face), (.92, face+.01), (1., face+.05),
           (1., .97), (.88, 1.), (0., 1.))

    def sausage(u, v):
        a = tau*u
        r, t = cut[round(v*(len(cut)-1))]
        x = side*(.77+.095*cos(phase))+.83*r*sin(a)
        # 纵剖后的火腿肠，一面拱起，一面被铲背压平。
        h = .58*cos(a) if cos(a) > 0 else -.45*abs(cos(a))**.29
        z = .96+r*(h+.115*sin(a)*sin(phase))
        p = bend(x, t, z)
        tint = k.mix("e85139", "ffa97f", .37+.36*sin(5*a+7*r+phase))
        colors[p] = k.mix(tint, "982007", (r-.88)*7.3)
        return p

    k.grid("烤肠", 16, len(cut)-1, sausage, lambda *p: colors[p], rough=.31)

    def chopped(u, v):
        r, t = ((0., -.99), (.83, -.98), (1., -.84), (1., .88), (0., 1.))[round(v*4)]
        x = -.78*side+.9*r*sin(tau*u)
        z = 1.01+.56*r*cos(tau*u)
        return bend(x, t, z)

    k.grid("酱拌洋葱", 11, 4, chopped,
           lambda x, y, z: k.mix("742508", "d9772c", .52+.51*sin(9*x+7*y-6*z)), rough=.34)


def _onion(k, rng, point, tilt=0.):
    _, y, z = point

    def tint(a, b, c):
        # 紫皮洋葱在铲口切碎，外皮和白芯落在同一块上。
        return k.mix("ffe9cc", "a52665", .51+3.6*(b-y)+1.65*(c-z))

    k.ell("洋葱", point, (.285, .186, .157), tint, seg=8, rings=4, power=.42,
          rot=(tilt, rng.uniform(-.55, .55), rng.uniform(-.64, .64)), rough=.34)


def _scallion(k, rng, point):
    green = rng.choice(("2a721d", "53991f", "72af27", "43841a"))
    with k.place(point, rot=(.13, rng.uniform(-.3, .3), rng.uniform(0, tau))):
        if rng.random() < .5:
            with k.place(scale=(1.26, .82, 1.)):
                k.torus("葱花", (0, 0, 0), .169, .083, green, seg=7, sides=4, rough=.39)
        else:
            k.ell("葱花", (0, 0, 0), (.32, .138, .112), green,
                  seg=7, rings=3, power=.53, rough=.37)


def _season(k, top, rng, rows):
    # 直接在面脊的真实顶点上落料，留出上层切段压住的位置。
    spots = [(i, j) for i in (15, 17, 19, 49, 51, 53, 55, 57, 59, 61, 63) for j in rows]
    for n, key in enumerate(rng.sample(spots, 9)):
        x, y, z = top[key]
        if n == 0:
            _onion(k, rng, (x, y, z+.064))
        elif n <= 3:
            _scallion(k, rng, (x, y, z+.037))
        else:
            k.ell("白芝麻", (x, y, z+.016), (.136, .071, .053), "fff4c3", seg=6, rings=3,
                  rot=(0, rng.uniform(-.41, .41), rng.uniform(0, pi)), rough=.46)


def _piece(k, phase, rng, rows):
    def bend(x, t, z):
        # 所有夹馅与面片共用一刀，切口向上微仰。
        y = (1.49*t+.27*(z-1)+.1*x*sin(phase)+.055*sin(3*x+.8*z+phase)
             + .074*sin(5.1*x+phase+z)*t*t)
        x += .054*sin(2*t+x+phase)+.022*x*sin(phase+4*t)
        z *= 1+.043*cos(2.2*x+phase+.8*t)+.044*sin(3.3*t+phase)+.024*cos(4*x+2*t)
        return x, y, z

    top = _sheet(k, bend, phase)
    side = 1 if cos(phase) > 0 else -1
    _egg(k, bend, phase)
    _core(k, bend, phase, side)
    for x, z in ((.63, 1.21), (1.26, .88)):
        _onion(k, rng, bend(-x*side, -1.04, z+.092*sin(4*x+phase)), .58)
    for x, z in ((.5, .8), (1.17, 1.23)):
        _scallion(k, rng, bend(-x*side, -1.011, z+.1*cos(5*x-phase)))
    _season(k, top, rng, rows)


def kao_leng_mian(k: Kitchen):
    k.plate()
    rng = Random(392)
    for x, y, angle, width, height, phase, rows in (
        (-4.76, -1.12, .74, .89, .86, 2.4, (1, 2, 3)),
        (-.27, -3.42, .07, .83, .82, .35, (1, 2, 3)),
        (4.54, -1.46, -.61, .8, .9, 5.7, (1, 2, 3)),
        (-2.4, 3., -.19, 1.02, .88, 3.6, (6, 7)),
        (2.77, 2.68, .37, .92, .82, 1.65, (6, 7)),
    ):
        with k.place((x, y, 0), rot=(0, 0, angle), scale=(1., width, height)):
            _piece(k, phase, rng, rows)
    # 一块窄些的边角朝前，压在两段长卷下面。
    with k.place((-.12, -.53, 0), rot=(0, 0, -.08), scale=(.87, .51, .82)):
        _piece(k, 5.08, rng, (1, 2))
    # 铲出的末两刀斜搭在前后两排的肩头。
    for position, angles, width, phase in (
        ((-2.83, .51, 1.959), (-.233, -.053, -.36), .88, 1.1),
        ((2.7, .56, 2.081), (-.085, .031, .74), .96, 4.3),
    ):
        with k.place(position, rot=angles, scale=(1., width, .86)):
            _piece(k, phase, rng, range(1, 8))

    # 刀口掉下的几粒葱末和洋葱，直接落在平底碟心。
    for x, y, color in ((-4.48, -4., "518526"), (-4.04, -4.14, "cb7693"),
                        (-3.14, -3.39, "7ba339"), (1.72, -5.2, "44832e"),
                        (2.26, -4.78, "8dac28"), (4.82, -4.15, "d28694")):
        k.ell("葱末", (x, y, .074), (.22, .12, .074), color, seg=6, rings=3,
              power=.5, rot=(0, 0, rng.uniform(0, pi)), rough=.41)
