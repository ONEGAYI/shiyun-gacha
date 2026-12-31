"""午餐米饭。饭勺拢出连续的饭心，只有露在外面的米粒单独造型。厘米制。"""
from bisect import bisect_right
from math import atan2, cos, dist, hypot, pi, sin, sqrt, tau
from random import Random

from kitchen import Kitchen


class _Mound:
    """按外弧的面积排米；配料和米粒取同一张三角网上的支点，整份随盘轻移。"""

    sides, rings = 168, 54

    def __init__(self, k, rng, radius, rise, shoulder, relief, colors, depth=0.):
        self.k, self.rng = k, rng
        self.colors = colors
        self.reserved = []
        self.rows, self.tilt, self.area = [], [], [0.]
        lip = .41 if depth else .21
        phase = rng.uniform(0, tau)
        # 一勺饭是一片相连的小团，起伏从团心到米缝逐级变小。
        flecks = [[rng.uniform(-1., 1.) for _ in range(self.sides//3)]
                  for _ in range(self.rings//3)]
        tints = {}
        for j in range(self.rings+1):
            # 肩越宽，越接近扣碗的直边；松散的炒饭则摊开在碟里。
            t = j/self.rings
            r = radius*t*(1+shoulder*(1-t*t))
            h = lip+rise*(1-t*t)
            self.tilt.append(atan2(2*rise*t, radius*(1+shoulder*(1-3*t*t))))
            if j:
                self.area.append(self.area[-1]+(r+last_r)*hypot(r-last_r, h-last_h))
            last_r, last_h = r, h
            ring = []
            for i in range(self.sides):
                a = tau*i/self.sides
                edge = (.065*sin(6*a+phase)+.047*sin(15*a)+.039*cos(25*a))
                if not depth:
                    edge *= 2.45-2*shoulder
                x, y = (r+t**4*edge)*cos(a), (r+t**4*edge)*sin(a)
                wave = (.81*sin(1.4*x+.73*y+phase)+.57*cos(1.07*y-1.36*x)
                        + .38*sin(2.6*y+1.83*x)*cos(1.47*y)+.43*cos(x+.74*y))
                tuft = sin(4.7*x+1.3*sin(2*y))*cos(3.83*y-.73*x)+.56*cos(4.4*y+4*x)
                fleck = flecks[(j-1)//3][i//3] if j else 0.
                ripple = (.69*sin(15*x-6*y+2.3*cos(4*y+2*x))+.59*cos(13*y+10*x+3*sin(x-4*y))
                          + .55*sin(17*h+12*y-7*x)+.44*fleck)
                z = h+(1-t**6)*(relief*wave+.082*tuft)+(.031+.014*t)*(1-t**14)*ripple
                point = x, y, z
                ring.append(point)
                tints[point] = k.mix(*colors, .57+.12*tuft+.44*ripple)
            self.rows.append(ring)

        # 底足落在平底碟心或碗底，内壁旁给上桌惯性留出余量。
        # 平碟只在中心收起 0.08 毫米，避免两枚重合极点在压缩时独自保留原高。
        foot = [(0., .008), (.42*radius, 0.), (.96*radius, 0.)]
        if depth:
            foot = [(0., -.8246*depth), (.25*radius, -.8246*depth),
                    (.7*radius, -.56*depth), (.93*radius, -.26*depth)]
        rows = [[(r*cos(tau*i/self.sides), r*sin(tau*i/self.sides), z)
                 for i in range(self.sides)] for r, z in foot]
        rows.extend(reversed(self.rows))
        n = len(rows)-1
        k.grid("饭心", self.sides, n, lambda u, v: rows[round(v*n)][round(u*self.sides)],
               lambda *xyz: tints.get(xyz, colors[0]), rough=.375)

    def _site(self, t, angle):
        """格内沿 Kitchen.grid 的实际对角线分两半，用重心坐标落到饭面。"""
        row = t*self.rings
        col = (angle/tau % 1)*self.sides
        j, i = int(row), int(col)
        u, v = col-i, row-j
        slope = self.tilt[j]+(self.tilt[j+1]-self.tilt[j])*v
        inner, outer = self.rows[j:j+2]
        a, b = inner[i], inner[(i+1) % self.sides]
        c, d = outer[i], outer[(i+1) % self.sides]
        if u+v > 1:
            a, b, c, u, v = d, c, b, 1-u, 1-v
        xyz = tuple(x+u*(y-x)+v*(z-x) for x, y, z in zip(a, b, c))
        return xyz, (0., slope, angle)

    def _grain_axes(self, t, angle, radius):
        # 两侧各探约半粒米，沿实际的饭面卧下，不跟随单个三角形的尖坡。
        dt, da = min(.024, .99*t, .99*(1-t)), .17/radius
        inner = self._site(t-dt, angle)[0]
        outer = self._site(t+dt, angle)[0]
        left = self._site(t, angle-da)[0]
        right = self._site(t, angle+da)[0]
        x, y, z = (a-b for a, b in zip(outer, inner))
        i, j, k = (a-b for a, b in zip(right, left))
        nx, ny, nz = y*k-z*j, z*i-x*k, x*j-y*i
        return 0., atan2(hypot(nx, ny), nz), atan2(ny, nx)

    def place(self, food, t, angle, spin, size, radius):
        center, axes = self._site(t, angle)
        self.reserved.append((center, size*radius))
        with self.k.place(center, rot=axes), self.k.place(rot=(0, 0, spin), scale=size):
            food(self.k, self.rng)

    def scatter(self, food, count, radius, sizes, edge=.88):
        for _ in range(20*count):
            t, a = edge*sqrt(self.rng.random()), self.rng.uniform(0., tau)
            p, _ = self._site(t, a)
            size = self.rng.uniform(*sizes)
            if any(dist(p, q) < size*radius+r for q, r in self.reserved):
                continue
            self.place(food, t, a, self.rng.uniform(0., tau), size, radius)
            count -= 1
            if not count:
                break

    def grains(self, count):
        rng, k = self.rng, self.k
        for i in range(count):
            # 等面积螺旋加一点打散量，不能在侧面排出一圈圈整齐的珠链。
            area = self.area[-1]*(i+rng.uniform(.12, .88))/count
            j = bisect_right(self.area, area)-1
            t = (j+(area-self.area[j])/(self.area[j+1]-self.area[j]))/self.rings
            angle = i*pi*(3-sqrt(5))+rng.uniform(-.11, .11)
            p, _ = self._site(t, angle)
            if any(dist(p, q) < .67*r for q, r in self.reserved):
                continue
            # 同一小团里的米顺着勺痕斜卧；边缘转向切线，避免支出碗外。
            x, y, _ = p
            axes = self._grain_axes(t, angle, hypot(x, y))
            spin = 1.48*sin(.93*x-.71*y)+1.35*cos(1.3*y)+rng.uniform(-.82, .82)-axes[2]
            if t > .951:
                spin = pi/2+rng.uniform(-.34, .34)
            with k.place(p, rot=axes), k.place(rot=(0, 0, spin)):
                _grain(k, rng, self.colors)


def _grain(k, rng, colors):
    # 露出一小段湿亮米腹，两头与软边都压回饭里。
    length, width = rng.uniform(.218, .302), rng.uniform(.113, .145)
    arch = rng.uniform(-.025, .025)
    crown = rng.uniform(.024, .043)
    tint = rng.uniform(.45, .94)
    profile = ((0., -.068), (1., -.022), (.86, .21*crown), (.51, .73*crown), (0., crown))

    def grain(u, v):
        r, z = profile[round(v*4)]
        t = r*cos(tau*u)
        return length*t, width*r*sin(tau*u)*(1+.19*t)+arch*t*t, z

    k.grid("米粒", 6, 4, grain,
           lambda x, y, z: k.mix(*colors, tint+3.5*z), rough=.31)


def _curd(k, rng):
    phase = rng.uniform(0., tau)

    def egg(u, v):
        a = tau*u
        r, h = ((0., -.15), (.76, -.11), (1., .08), (.62, .25), (0., .255))[round(v*4)]
        fold = sin(3*a+phase)+.72*sin(5*a-phase)
        r *= 1+.21*fold
        return .74*r*cos(a), .5*r*sin(a), h+r*(.124*fold+.1*cos(2*a))

    k.grid("炒蛋", 12, 4, egg,
           lambda x, y, z: k.mix("eb7706", "ffe153", .36+1.9*z+.46*sin(8*x-3*y+phase)),
           rough=.36)


def _scallion(k, rng):
    shade = rng.choice(("216423", "359324", "5eac21", "228240"))
    with k.place(rot=(rng.uniform(-.65, .65), 0, 0), scale=(1.12, .88, 1.)):
        k.lathe("葱花", [(.235, -.06), (.248, .22), (.143, .23), (.135, -.06), (.235, -.06)],
                lambda x, y, z: k.mix(shade, "abe34e", .07+1.47*z+.17*sin(5*x)),
                seg=7, rough=.32)


def _prawn(k, rng):
    # 虾身从粗圆的头端卷向细尾，六节虾背之间微凹，虾腹透乳白。
    def point(u, v):
        a, b = 4.91*(u-.5), tau*v
        joint = (.5+.5*cos(tau*6*u))**3
        r = (.54-.32*u**1.8)*(1-.105*joint)*min(1., sqrt(13*u), sqrt(23*(1-u)))
        ridge = .815+.038*sin(5*u)+r*cos(b)
        return ridge*cos(a), ridge*sin(a), .145+.08*cos(5*u)+.91*r*sin(b)

    def tint(x, y, z):
        u = atan2(y, x)/4.91+.5
        stripe = (.5+.5*cos(6*tau*u+.45))**3
        return k.mix("fff2cd", "ff632e", .13+1.18*(hypot(x, y)-.8)+.71*stripe+.18*u)

    k.grid("虾仁", 30, 9, point, tint, wrap_u=False, wrap_v=True, rough=.265)


def _ham(k, rng):
    k.ell("火腿丁", (0, 0, .108), (.37, .311, .293),
          lambda x, y, z: k.mix("c92e3a", "ffac91", .43+z+.38*sin(5*x+2*y)),
          seg=8, rings=4, rot=(.25, .05, 0.), rough=.36, power=.24)


def _pea(k, rng):
    k.ell("青豆", (0., 0., .08), (.34, .327, .3),
          lambda x, y, z: k.mix("268226", "a2d83a", .29+1.3*z+.13*cos(7*x)),
          seg=8, rings=4, rough=.32)


def _carrot(k, rng):
    k.ell("胡萝卜丁", (0., 0., .056), (.265, .237, .24),
          lambda x, y, z: k.mix("de390c", "ff9832", .49+z+1.05*x),
          seg=8, rings=4, power=.37, rough=.38)


def _slice(k, rng):
    # 暗红肠衣沿切边翻上来。白色脂肪嵌在切面内，不另外悬浮一层小球。
    phase = rng.uniform(0., tau)
    cut = [(0., -.17), (.92, -.17), (1., -.116), (1., .17), (.946, .23),
           (.84, .224), (.64, .22), (.43, .215), (.23, .216), (0., .21)]

    def point(u, v):
        a = tau*u
        r, z = cut[round(v*(len(cut)-1))]
        d = r*(1+.042*cos(3*a+phase)+.031*sin(7*a))
        return .896*d*cos(a), .74*d*sin(a), z+.036*d*sin(4*a+phase)

    def tint(x, y, z):
        radius = hypot(x/.896, y/.74)
        if radius > .90 or z < 0:
            return k.mix("761d12", "a62113", .5+.44*sin(7*x-9*y))
        if rng.random() < .145:
            return k.mix("f3aa74", "ffe5b9", rng.random())
        return k.mix("ad211d", "ef6140", .56+.39*cos(13*x-7*y)+.26*sin(17*y))

    with k.place((0, 0, rng.uniform(-.08, .017)), rot=(rng.uniform(-.38, .38), .09, 0)):
        k.grid("腊肠片", 18, len(cut)-1, point, tint, rough=.26)


def egg_fried_rice(k: Kitchen):
    k.bowl(14.8, 3.75)
    hill = _Mound(k, Random(490), 6.27, 2.12, .14, .18, ("ffd560", "fff7c0"), depth=3.75)
    hill.scatter(_scallion, 11, .243, (.84, 1.34), edge=.21)
    hill.scatter(_curd, 38, .52, (.62, 1.51), edge=.82)
    hill.scatter(_scallion, 16, .23, (.74, 1.12))
    hill.grains(638)


def yangzhou_fried_rice(k: Kitchen):
    k.plate(19.6)
    hill = _Mound(k, Random(500), 6.75, 3.55, .08, .182, ("ffc766", "fff7c2"))
    for t, a, spin, size in ((.11, 1.2, .31, 1.06), (.54, -1.19, 2.3, .93),
                             (.61, -2.52, 1.07, .93), (.51, .15, -2., .89),
                             (.57, 2.67, 1.25, .81)):
        hill.place(_prawn, t, a, spin, size, 1.2)
    hill.scatter(_ham, 23, .39, (.82, 1.14))
    hill.scatter(_pea, 17, .342, (.8, 1.18))
    hill.scatter(_curd, 16, .49, (.53, .95))
    hill.scatter(_scallion, 9, .243, (.7, 1.1))
    hill.grains(605)


def sausage_fried_rice(k: Kitchen):
    k.plate(16.9)
    hill = _Mound(k, Random(530), 5.36, 4.53, .44, .113, ("e9ad62", "fff1be"))
    # 斜卧的切片一部分随倒扣露出，另一部分边缘仍埋在饭里。
    for t, a, spin, size in ((.286, -2.35, .69, 1.08), (.235, -.21, -.71, .91),
                             (.48, -1.52, .96, .97), (.64, -2.78, .57, .82),
                             (.83, -2.32, 1.69, 1.05), (.60, -.58, -.46, 1.08),
                             (.86, -1.03, .95, .89), (.39, 2.57, 1.33, .92),
                             (.69, .46, .65, 1.09), (.45, 1.26, -.12, .86),
                             (.83, 2.04, 1.89, .95), (.81, 3.05, .65, .81)):
        hill.place(_slice, t, a, spin, size, .887)
    hill.scatter(_scallion, 8, .24, (.84, 1.24), edge=.215)
    hill.scatter(_carrot, 13, .28, (.7, 1.13))
    hill.scatter(_scallion, 11, .25, (.75, 1.11))
    hill.grains(620)


def steamed_rice(k: Kitchen):
    first = len(k.parts)
    k.bowl(13.5, 5.25)
    # 饭白、瓷也白，碗腹加一层渐深的青釉，把两道亮边分开。
    bowl = k.parts[first]
    bowl.colors = [k.mix(rgb, "246577", .38-.13*z+.06*cos(16*atan2(y, x)))
                   for (x, y, z), rgb in zip(bowl.verts, bowl.colors)]
    hill = _Mound(k, Random(730), 5.71, 2.46, .23, .225, ("f7edd9", "ffffff"), depth=5.25)
    hill.grains(634)
