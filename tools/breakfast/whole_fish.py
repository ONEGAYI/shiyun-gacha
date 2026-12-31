"""长盘整鱼。头朝左、背在远侧；沿侧卧鱼的脊线切截面，单位为厘米。"""
from math import atan, atan2, cos, exp, hypot, pi, sin, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface, _scallion


def _platter(k, braised):
    # 圆润的船形碟。描金、两道釉下弦纹和釉面共用一个剖面。
    rx, ry = (16.8, 10.8) if braised else (18.5, 10.35)
    glaze = "f5f6ed"
    rim = "255769" if braised else "26757c"
    profile = (
        (0, -.56, glaze), (.45, -.56, glaze), (.48, -1.02, glaze),
        (.51, -1.12, glaze), (.56, -1.12, glaze), (.58, -.64, glaze),
        (.70, -.50, glaze), (.87, -.30, glaze), (.94, .06, glaze),
        (.99, .77, glaze), (1, 1.03, "caa660"), (.999, 1.10, "b48a47"),
        (.991, 1.14, glaze), (.983, 1.125, glaze), (.974, 1.04, rim),
        (.967, .95, rim), (.958, .79, glaze), (.95, .66, glaze),
        (.946, .60, rim), (.94, .51, glaze), (.91, .14, glaze),
        (.869, 0, glaze), (.65, 0, glaze), (.32, 0, glaze), (0, 0, glaze),
    )
    tones = {z: color for _, z, color in profile}

    def oval(a, r, z):
        c, s = cos(a), sin(a)
        f = r/(abs(c)**2.45+abs(s)**2.45)**(1/2.45)
        return rx*c*f, ry*s*f, z

    def china(u, v):
        r, z, _ = profile[round(v*(len(profile)-1))]
        return oval(tau*u, r, z)

    k.grid("长碟 · 青釉鱼盘", 80, len(profile)-1, china, lambda x, y, z: tones[z], rough=.24)

    # 红烧汁收得较厚，豉油边缘透出淡金；两盘都只铺在内沿以内的平底。
    h = .22 if braised else .115
    levels = ((1, 0), (.994, .65), (.98, 1.04), (.958, 1),
              (.91, 1), (.78, 1), (.62, 1), (.43, 1), (.22, 1), (0, 1))

    def liquid(u, v):
        r, z = levels[round(v*(len(levels)-1))]
        a = tau*u
        r *= (.805 if braised else .754)+.017*sin(5*a)+.008*cos(13*a)+.01*sin(8*a)
        return oval(a, r, z*h)

    def sauce(x, y, z):
        edge = (abs(x/rx)**2.45+abs(y/ry)**2.45)**2
        light = .13+.095*sin(1.75*x+2.25*y)+.08*cos(3*y-x)+1.48*edge+1.2*(1-z/h)
        if braised:
            return k.mix("4c1107", "d84c10", .77*light)
        return k.mix("4f1b0b", "f59823", light+.11)

    k.grid("酱汁底 · "+("红烧汁" if braised else "蒸鱼豉油"), 80, len(levels)-1,
           liquid, sauce, rough=.14)
    oil = Random(36).uniform
    for x, y, count in ((-7.2, -5.4, 4), (1.1, -6.55, 6), (7., -4.7, 3),
                        (10.7, 2.9, 5), (-8.6, 4.1, 2)):
        for j in range(count):
            r = oil(.21, .37) if not j else oil(.084, .196)
            a = 2.25*j
            k.ell("香油花", (x+.38*j*cos(a), y+.17*j*sin(a), h-.014),
                  (1.4*r, r, .046), "b73f12" if braised else "eb9c34",
                  seg=9, rings=4, rough=.11)


# 轴向位置、背腹中线、半幅、侧卧后的顶高、离盘高度。鲈鱼头长，鲫鱼吻短而背隆。
_BASS = (
    (-14.6, -.41, 0, 1.65, 1.65), (-14.43, -.46, .74, 2.15, .93),
    (-14.08, -.51, 1.22, 2.43, .65), (-13.2, -.39, 1.79, 3.18, .26),
    (-12, -.18, 2.38, 3.85, .07), (-10.4, .02, 2.98, 4.26, 0),
    (-8., .20, 3.59, 4.53, 0), (-5., .24, 4.12, 4.75, 0),
    (-2.5, .19, 4.25, 4.62, 0), (1., .03, 3.87, 4.11, 0),
    (4.2, -.18, 2.99, 3.12, 0), (7., -.30, 1.92, 2.08, .04),
    (8.84, -.24, 1.28, 1.43, .11), (9.66, -.12, 1.11, 1.17, .22),
    (10.1, -.10, .84, .99, .36), (10.36, -.06, 0, .65, .65),
)
_CARP = (
    (-13.1, -.68, 0, 1.66, 1.66), (-12.84, -.61, .85, 2.12, .92),
    (-12.28, -.41, 1.45, 2.66, .53), (-11.2, -.10, 2.26, 3.53, .12),
    (-9.85, .11, 3.12, 4.29, 0), (-8.3, .29, 3.99, 4.76, 0),
    (-6.3, .49, 4.85, 5.09, 0), (-4.4, .47, 5.21, 5.14, 0),
    (-2.3, .31, 5.32, 4.92, 0), (.1, .07, 5.07, 4.64, 0),
    (2.5, -.18, 4.34, 4.04, 0), (4.45, -.39, 3.28, 3.17, 0),
    (6.25, -.54, 2.19, 2.22, .08), (7.67, -.47, 1.58, 1.43, .13),
    (8.48, -.31, 1.39, 1.24, .24), (8.91, -.20, .94, 1.07, .33),
    (9.12, -.17, 0, .68, .68),
)


def _section(profile, x):
    for p, q in zip(profile, profile[1:]):
        if x <= q[0]:
            t = (x-p[0])/(q[0]-p[0])
            return tuple(a+(b-a)*t for a, b in zip(p[1:], q[1:]))
    return profile[-1][1:]


def _body(k, profile, braised):
    # 把鳃盖边和每刀两侧的翻边直接放在同一张皮上，在刀口处才加密经线。
    gill = -8.15 if braised else -8.86
    scores = (-4.9, -1.73, 1.15, 3.85) if braised else (-5., -1.45, 2.08, 5.16)
    seams = (gill, *scores)
    first, last = profile[0][0], profile[-1][0]
    rings = [x for x, *_ in profile if all(abs(x-s) > .74 for s in seams)]
    rings += [x/4 for x in range(-54, 37) if first < x/4 < last
              and all(abs(x/4-s) > .74 for s in seams)]
    rings += [s+d for s in seams for d in (-.72, -.45, -.28, -.13, 0, .12, .26, .41, .64)]
    rings = sorted(set(rings))
    grain = Random(275).uniform
    shades = {}

    def skin(u, v):
        # 上侧有鳞迹与刀口，下侧只需要保留截面和压平的落点。
        a = pi*(u/.75 if u <= .75 else 1+(u-.75)/.25)
        c, s = cos(a), sin(a)
        t = rings[round(v*(len(rings)-1))]
        show = max(0., s)
        taper = max(0., min(1., (t+8)/2.9, (last-t)/3.2))
        x = t+taper*((-1.55 if braised else 2.38)*c+.14*sin(5*a+.42*t))
        x += max(0., 1-abs(t-gill)/2.5)*(.86*show+.31*c-.53)
        mid, w, h, low = _section(profile, x)
        y = mid+w*c
        if not w:
            shades[x, mid, h] = "763217" if braised else "a5957f"
            return x, mid, h
        dist = min(abs(t-m) for m in scores)
        groove = exp(-(dist/(.245 if braised else .326))**2)*show
        edge = exp(-((dist-.49)/.22)**2)*show
        cheek = exp(-((t-gill)/.135)**2)*show
        # 蒸熟的鱼肉在切口隆起；红烧鱼煎出的皱皮不与刀纹同向。
        scales = sin(10*x+1.15*sin(9*y))*.48+.52*cos(10*y+1.14*cos(8*x))
        grainy = grain(-1, 1)
        skin_fold = .44*sin(5*y+2.8*x)+.33*cos(8*x-4*y)+.23*grainy
        texture = (.12 if braised else .06)*skin_fold+.048*scales
        z = low+(h-low)*max(0., .50+.53*s)/1.03
        z += show*(texture+.18*edge-.86*groove-.245*cheek)
        grain_tone = .13*scales+.1*grainy+.09*skin_fold
        if braised:
            glaze = .575+grain_tone+.09*sin(2*x+y)+.08*cos(x-2*y)
            glaze += .38*edge-.27*groove-.36*cheek-.22*c*c
            color = k.mix("541107", "ff871d", glaze)
            color = k.mix(color, "f6a045", .65*max(0, skin_fold)*edge)
            color = k.mix(color, "661508", .54*exp(-((z-.34)/.67)**2))
        else:
            # 银皮从背向腹渐浅，深斑只落在背侧；豉油沿下沿浸染。
            silver = .56-.51*c+grain_tone-.22*(t < gill)
            spots = max(0., cos(5*x+sin(8*y))*sin(6*y-1.2*x))**3
            color = k.mix("373d3b", "fff5df", silver-.61*spots*max(0., .52+c))
            color = k.mix(color, "fff7e6", (1.58*edge+groove)*(1-.36*c))
            color = k.mix(color, "69452e", .70*cheek+.18*groove)
            color = k.mix(color, "b76626", .56*exp(-((z-.38)/.56)**2))
        point = x, y, z
        shades[point] = color
        return point

    return k.grid("整鱼 · "+("鲫鱼" if braised else "鲈鱼"), 56, len(rings)-1, skin,
                  lambda *p: shades[p], rough=.16 if braised else .24)


def _fins(k, profile, braised, top):
    # 顺着鳍条展成扇面；一根鳍条从根部连续伸到边缘，鳍膜在两根鳍条间略低。
    dark, light = ("501809", "d97925") if braised else ("474746", "c3b18b")

    def fan(name, ribs, ray, against_skin=False):
        colors = {}

        def membrane(u, v):
            ridge = round(2*ribs*u) % 2
            (x, y, z), (a, b, c) = ray(u)
            t = v*(1-(.046*ridge+.022*sin(41*u))*v**3)
            x, y = x+(a-x)*t, y+(b-y)*t
            z = (top(x, y)+.016 if against_skin else z+(c-z)*t-.21*sin(pi*t))
            z += .064*ridge+.045*sin(u*15+v*4)
            colors[x, y, z] = k.mix(dark, light, .34+.44*ridge+.13*sin(12*u)-.25*v)
            return x, y, z

        return k.grid(name, ribs*2, 12 if against_skin else 5, membrane, lambda *p: colors[p],
                      wrap_u=False, rough=.21)

    def tail(u):
        s = 1-2*u
        fork = 11.1+1.97*abs(s)**.87 if braised else 13.15+1.29*abs(s)**1.32
        root = profile[-1][0]-1.43
        return ((root+.27*s*s, -.32+s, .78+.05*s),
                (fork+.16*s, -.12+(3.74 if braised else 3.24)*s, .86+.39*s*s+.21*s))

    fan("尾鳍", 18, tail)

    def skirt(name, start, end, width, side):
        def ray(u):
            t = u if side > 0 else 1-u
            x = start+(end-start)*t
            mid, w, h, _ = _section(profile, x)
            breadth = width*(.26+.79*sin(pi*t)**.66)
            return ((x, mid+side*(w-.57), .48*h),
                    (x+1.52+.59*t, mid+side*(w+breadth), .46+.47*sin(pi*t)))
        fan(name, 11, ray)

    if braised:
        skirt("背鳍", -4.9, 3.05, 1.13, 1)
    else:
        skirt("背鳍", -6.5, -1.6, 1.2, 1)
        skirt("背鳍", -.78, 4.56, .89, 1)
    skirt("臀鳍", 2.82, 5.96, .98, -1)
    skirt("腹鳍", -5.86, -4.25, .62, -1)

    def pectoral(u):
        return ((-7.36+.36*u, -.65-u, 0), (-4.18+.7*cos(pi*u), -1.79-1.83*u, 0))

    return fan("胸鳍", 10, pectoral, True)


def _head(k, start, braised, top):
    # 鱼眼贴合倾斜的头骨。熟眼只有浅浅的珠白色，不画黑色的卡通瞳孔。
    x, y = (start+2.48, .62) if braised else (start+2.76, .73)
    socket = ((.68, -.07, "382313"), (.59, .035, "513c26"), (.49, .09, "948261"),
              (.42, .11, "564833"), (.37, .16, "dbcb9d"), (.28, .22, "eee6c9"),
              (.19, .26, "c2ba96"), (0, .28, "9c997a"))
    colors = {}

    def eye(u, v):
        r, h, tone = socket[round(v*(len(socket)-1))]
        a, b = x+r*cos(tau*u), y+.93*r*sin(tau*u)
        point = a, b, top(a, b)+h
        colors[point] = k.mix(tone, "b36011", .31 if braised else 0)
        return point

    k.grid("鱼眼", 20, len(socket)-1, eye, lambda *p: colors[p], rough=.16)
    for d, color, r in ((0, "3f1d11", .13), (-.195, "d7ae7c", .10)):
        points = []
        for j in range(14):
            t = j/13
            x = start+.19+(1.94 if braised else 2.97)*t
            y = (-.55 if braised else -.36)+d-.94*t-.23*sin(t*pi)
            points.append((x, y, top(x, y)+.021))
        k.tube("鱼唇", points, [r*(1-.74*(j/13)**2) for j in range(14)],
               k.mix(color, "8e3309", .62 if braised else 0), sides=6, rough=.26)


def _seat(surface, part):
    # 由鱼身和先放的配料承托，着落处只压进约四分之一毫米。
    dz = max(surface(x, y)-z for x, y, z in part.verts)-.025
    part.verts = [(x, y, z+dz) for x, y, z in part.verts]
    surface.add(part)


def _julienne(k, top, surface):
    # 葱姜与红椒从中段向两端散开。薄条搭过刀口，剖面随切丝的卷曲翻面。
    rand = k.rng.uniform
    for i in range(23):
        if i < 5:
            name, color, width = "姜丝", "f6d074", .116
        elif i in (10, 17, 21):
            name, color, width = "红椒丝", "fa3011", .14
        else:
            name, color = "葱丝", k.rng.choice(("11802e", "37ab24", "63bd21", "e6edbc"))
            width = rand(.14, .193)
        cx = (-4.8, -1.8, .45, 3.24)[i % 4]+rand(-.68, .68)
        cy, length = rand(-1.5, .52), rand(4.5, 7.14)
        angle = rand(-.64, .64)+.056*cx
        phase, curl, arch = rand(0, tau), rand(.32, .96), rand(.1, .33)
        rings, support = [], []
        for j in range(19):
            t = j/18
            along, across = length*(t-.5), curl*sin(phase+t*5.7)
            x = cx+along*cos(angle)-across*sin(angle)
            y = cy+along*sin(angle)+across*cos(angle)
            direction = angle+atan2(5.7*curl*cos(phase+5.7*t), length)
            twist = .94*sin(phase+5*t)
            ring = []
            for m in range(6):
                u = tau*m/6
                d = width*cos(twist)*cos(u)
                ring.append((x-d*sin(direction), y+d*cos(direction),
                             .052*sin(u)+width*sin(twist)*cos(u)))
            rings.append(ring)
            support.append(max(top(a, b)-c for a, b, c in ring))

        # 以切丝两边的较高处为准。跨槽时邻近截面托起低谷，避免整根架高。
        path = [max(c-.116*(l-j)**2 for l, c in enumerate(support)) for j in range(19)]

        def ribbon(u, v):
            idx = round(18*v)
            x, y, z = rings[idx][round(6*u)]
            return x, y, z+path[idx]+arch*sin(pi*v)

        part = k.grid(name, 6, 18, ribbon,
                      lambda x, y, z: k.mix(color, "fff6b8", .21+.2*sin(.94*x+phase)), rough=.27)
        _seat(surface, part)


def _aromatics(k, top, surface):
    rand = k.rng.uniform
    # 姜片、整蒜与葱花沿鱼背散落；先按实际坡度倾斜，再找最下方的接触点。
    landed = []
    for i in range(48):
        size = .65 if i < 6 else rand(.243, .338)
        for _ in range(60):
            x, y = rand(-7.7, 6.2), rand(-3.99, 2.74)
            dx = (top(x+size, y)-top(x-size, y))/(2*size)
            dy = (top(x, y+size)-top(x, y-size))/(2*size)
            if top(x, y) < 1.6 or hypot(dx, dy) > .97:
                continue
            if all(hypot(x-a, y-b) > size+r for a, b, r in landed):
                break
        else:
            continue
        landed.append((x, y, size))
        with k.place((x, y, 0), rot=(0, -atan(hypot(dx, dy)), atan2(dy, dx))):
            if i < 3:
                part = k.ell("蒜瓣", (0, 0, 0), (.84, .53, .33),
                             lambda x, y, z: k.mix("af460b", "ffc661", .49+z),
                             seg=10, rings=6, rot=(0, 0, rand(0, pi)), rough=.19)
            elif i < 6:
                part = k.box("姜片", (0, 0, 0), (1.47, .84, .19), "df812d",
                             rot=(0, 0, rand(0, pi)), rough=.24, bevel=.08)
            else:
                with k.place(scale=(1, 1, .76)):
                    part = _scallion(k, k.rng, 0, 0, 0, size, rand(.2, 1.3), red=i % 7 == 0)
                if part.name == "葱花":
                    part.colors = [k.mix(c, "83d82a", .2) for c in part.colors]
        _seat(surface, part)


def _serve(k, profile, angle, braised):
    # 鱼与食器共用长轴；查询支撑面时要回到已经转过角度的盘上坐标。
    surface = _Surface()
    c, s = cos(angle), sin(angle)

    def top(x, y):
        return surface(c*x-s*y, s*x+c*y)

    with k.place(rot=(0, 0, angle)):
        _platter(k, braised)
        surface.add(_body(k, profile, braised))
        _head(k, profile[0][0], braised, top)
        surface.add(_fins(k, profile, braised, top))
        if braised:
            _aromatics(k, top, surface)
        else:
            _julienne(k, top, surface)


def steamed_bass(k: Kitchen):
    _serve(k, _BASS, .51, False)


def braised_fish(k: Kitchen):
    _serve(k, _CARP, .59, True)
