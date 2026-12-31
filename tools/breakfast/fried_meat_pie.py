"""油炸肉馅饼。一刀分成两半，壳、面瓤和肉末在断口处共边。"""
from math import cos, pi, sin
from random import Random

from kitchen import Kitchen


# 从触盘处绕到上肩的半径、高度、火色；顶盖接在最后一圈之上。
_EDGE = (
    (4.76, 0., .79), (5.07, .08, .77), (5.32, .28, .66),
    (5.48, .55, .56), (5.56, .91, .49), (5.60, 1.24, .41),
    (5.54, 1.61, .53), (5.41, 1.93, .58), (5.22, 2.17, .66),
    (5.02, 2.37, .59),
)
_RINGS = 28


def _rim(rows):
    """在 XZ 平面上从左下角逆时针走一圈。"""
    return (rows[0][:-1] + [row[-1] for row in rows[:-1]] +
            rows[-1][:0:-1] + [row[0] for row in rows[:0:-1]])


class _Half:
    def __init__(self, kitchen, seed):
        self.k = kitchen
        self.rng = Random(seed)
        self.phase = self.rng.uniform(-pi, pi)
        self.vertices, self.colors, self.faces = [], [], []

    def point(self, xyz, color):
        self.vertices.append(xyz)
        self.colors.append(color)
        return len(self.vertices)-1

    def join(self, outer, inner):
        for i in range(len(outer)):
            self.faces.append((outer[i-1], outer[i], inner[i], inner[i-1]))

    def gold(self, heat):
        tint = self.k.mix("ffe17c", "f6a326", heat*2.04)
        return self.k.mix(tint, "ac4812", (heat-.45)*1.62)

    def radius(self, angle):
        return (1 + .015*sin(3*angle+self.phase) + .009*cos(7*angle-self.phase)
                + .005*sin(13*angle+self.phase))

    def crown(self):
        # 半圆越往里采样越疏，避免圆心堆点。泡根受油较深，薄的泡顶透金。
        rand = self.rng.uniform
        bubbles = []
        for _ in range(176):
            a = rand(0, pi)
            r = 4.68*self.rng.random()**.5
            size = rand(.11, .33)
            bubbles.append((r*cos(a), r*sin(a), size, size*rand(.27, .48)))
        rows = []
        for j in range(_RINGS+1):
            row = []
            count = 4*j
            for i in range(count+1):
                angle = pi*(i + (rand(-.15, .15) if 0 < i < count else 0))/max(1, count)
                t = (j + (rand(-.15, .15) if 0 < j < _RINGS else 0))/_RINGS
                radius = 4.76*t*(1+t*(self.radius(angle)-1))
                x, y = radius*cos(angle), radius*sin(angle)
                bump = .11*self.rng.random()**6
                heat = (.50 + .094*sin(2*x-y+self.phase) + .081*cos(3.3*y+.9*x)
                        + .087*sin(5*x+4*y) + .063*t + rand(-.14, .14) - 1.3*bump)
                for u, v, size, height in bubbles:
                    w = 1 - ((x-u)**2 + (y-v)**2)/size**2
                    if w > 0:
                        bump = max(bump, height*w)
                        heat += .16-.48*w
                z = (3.14-.27*t**2-.27*t**6 + .079*sin(1.45*x+.56*y+self.phase)
                     + .066*cos(2*y-.39*x) + .027*sin(7*x-4*y) + bump)
                row.append(self.point((x, y, z), self.gold(heat)))
            if j:
                # 哪段圆弧的边中点先到，就把那一边缝在另一条弧的当前点上。
                inner = rows[-1]
                a = b = 0
                while b < count or a < len(inner)-1:
                    if (2*a+1)*count < (2*b+1)*(len(inner)-1):
                        self.faces.append((inner[a], row[b], inner[a+1]))
                        a += 1
                    else:
                        self.faces.append((inner[a], row[b], row[b+1]))
                        b += 1
            rows.append(row)
        top = [row[-1] for row in rows[::-1]] + [row[0] for row in rows[1:]]
        return top, rows[-1]

    def crust(self):
        top, shoulder = self.crown()
        rand = self.rng.uniform
        sides = []
        for radius, height, heat in _EDGE:
            row = []
            for i in range(len(shoulder)):
                a = pi*i/(len(shoulder)-1)
                wave = sin(17*a+height+self.phase) + .6*sin(33*a-1.5*height)
                bump = .12*self.rng.random()**7 if height else 0.
                r = radius*self.radius(a) + .029*wave + bump
                z = height*(1+.022*cos(5*a+self.phase)+.009*wave)
                tone = heat+.14*sin(8*a+height)+.09*wave-1.35*bump+rand(-.11, .11)
                row.append(self.point((r*cos(a), r*sin(a), z), self.gold(tone)))
            sides.append(row)
        for lower, upper in zip(sides, sides[1:]+[shoulder]):
            for i in range(len(lower)-1):
                self.faces.append((lower[i], lower[i+1], upper[i+1], upper[i]))

        # 盘底是平面，只需一把扇。断口的下边与扇面共用整条直径。
        base = sides[0]
        x0, x1 = (self.vertices[i][0] for i in (base[-1], base[0]))
        bottom = [base[-1]] + [self.point((x0+(x1-x0)*i/(len(top)-1), 0., 0.), "b25e1c")
                               for i in range(1, len(top)-1)] + [base[0]]
        center = self.point((0., 2., 0.), "ba6627")
        loop = bottom[:-1]+base[:-1]
        for i in range(len(loop)):
            self.faces.append((center, loop[i], loop[i-1]))
        return _rim([bottom] + [[row[-1], row[0]] for row in sides[1:]] + [top])

    def mince(self):
        # 剁出的肉末长短、走向不同，紧实处相互黏连，间隙里有湿润的碎葱。
        rand = self.rng.uniform
        for _ in range(310):
            green = self.rng.random() < .045
            if green:
                tint = self.rng.choice(("468323", "74a631", "89ac37"))
                length, width, rise = rand(.18, .35), rand(.088, .14), .235
            else:
                tint = self.rng.choice(("bb7450", "e4a477", "cc9169", "dd9970",
                                        "f1bf86", "bc7a57", "e6ae81", "ffce90"))
                length, width, rise = rand(.13, .39), rand(.074, .20), rand(.10, .21)
            a = rand(0, pi)
            yield (rand(-4.88, 4.88), rand(.41, 2.65), cos(a), sin(a), length, width, rise, tint)

    def filling(self):
        # 只在一张连续切面上起伏，不逐粒造球。交叠处取最靠镜头的肉粒。
        rand = self.rng.uniform
        mince = list(self.mince())
        nx, nz = 4*_RINGS, 2*len(_EDGE)
        rows = []
        for j in range(nz+1):
            row = []
            for i in range(nx+1):
                u = 2*(i+(rand(-.16, .16) if 0 < i < nx else 0))/nx-1
                v = (j+(rand(-.16, .16) if 0 < j < nz else 0))/nz
                x = 4.27*u + .56*u**7*(1-(2*v-1)**2)
                floor = .55 + .10*u**4 + .082*sin(3.5*x+self.phase)
                top = 2.55 - .32*u**2 - .23*u**6 + .079*sin(3.1*x-self.phase)
                z = floor+(top-floor)*v
                base = self.k.mix("824325", "d6a176", .47+.22*sin(4*x-3*z)+rand(-.23, .23))
                bump, color = 0., base
                for cx, cz, c, s, length, width, rise, tint in mince:
                    dx, dz = x-cx, z-cz
                    if abs(dx) > .4 or abs(dz) > .4:
                        continue
                    w = 1 - ((c*dx+s*dz)/length)**2 - ((c*dz-s*dx)/width)**2
                    if w > 0 and rise*w**.5 > bump:
                        bump = rise*w**.5
                        color = self.k.mix(base, tint, .25+1.8*w)
                # 面皮被热气撑开，馅的边缘有地方贴着面瓤，有地方缩成小空腔。
                edge = max(0., 1-min(i, nx-i, j, nz-j)/3)**2
                gap = edge*(.5+.5*cos(2.3*x+4*z))
                y = .19*gap - bump + .034*sin(4*x+7*z)+rand(-.039, .039)
                row.append(self.point((x, y, z), self.k.mix(color, "7f3b18", .65*gap)))
                if i and j:
                    self.faces.append((rows[-1][i-1], rows[-1][i], row[i], row[i-1]))
            rows.append(row)
        return _rim(rows)

    def bake(self, name):
        outer, inner = self.crust(), self.filling()
        last = outer
        for t, tint in ((.10, "f7b136"), (.24, "ffe697"), (.43, "fff5d5"),
                        (.64, "fff7d9"), (.82, "ffe4b1")):
            row = []
            for a, b in zip(outer, inner[::2]):
                x, y, z = (u+t*(v-u) for u, v in zip(self.vertices[a], self.vertices[b]))
                # 麦色薄壳之内留白面瓤，压出细碎的孔隙，直到两侧收口。
                pore = self.rng.random()**6 * min(1., 3*t)
                y += .14*pore + self.rng.uniform(-.06, .02)
                row.append(self.point((x, y, z), self.k.mix(tint, "c77c37", .72*pore)))
            self.join(last, row)
            last = row
        # 馅心只在刀口加倍采样。面瓤的每条边接两段肉馅，不留悬边。
        for i, b in enumerate(last):
            a = last[i-1]
            left, mid, right = inner[2*i-2], inner[2*i-1], inner[2*i]
            self.faces.extend(((a, b, mid), (b, right, mid), (a, mid, left)))
        # 刀口稍向上斜，平放时也能从手机机位看见底部包边。
        verts = [(x, y+.33*(z-1.36)*max(0., 1-y/4), 1.1*z) for x, y, z in self.vertices]
        palette = dict(zip(verts, self.colors))
        self.k.mesh(name, verts, self.faces, lambda *p: palette[p], rough=.39)


def fried_meat_pie(k: Kitchen):
    k.plate(diameter=21)
    with k.place(offset=(-2.06, 1.72, 0), rot=(0, 0, .96)):
        _Half(k, 551).bake("炸肉饼 · 后半")
    with k.place(offset=(1.48, -4.75, 0), rot=(0, 0, .30)):
        _Half(k, 286).bake("炸肉饼 · 前半")
