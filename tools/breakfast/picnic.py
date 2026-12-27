"""切开看馅心：糯米包油条、厚蛋三明治。尺寸以厘米计。"""

from math import atan, cos, hypot, pi, sin, tau
from random import Random


def _skin(k, name, rings, color, rough):
    """自底向上缝合逆时针轮廓，两端收面。"""
    n = len(rings[0])
    verts = [p for ring in rings for p in ring]
    faces = []
    for row in range(1, len(rings)):
        for i in range(n):
            a, b = row*n+i, row*n+(i+1) % n
            faces.append((a-n, b-n, b, a))
    for start, reverse in ((0, True), (len(verts)-n, False)):
        mid = len(verts)
        verts.append(tuple(sum(axis)/n for axis in zip(*verts[start:start+n])))
        for i in range(n):
            tri = mid, start+i, start+(i+1) % n
            faces.append(tri[::-1] if reverse else tri)
    k.mesh(name, verts, faces, color, rough=rough)


def _cruller(k, rng, side, z):
    # 刀口切开两瓣油条，褐色脆壳内留下一圈浅色面筋和塌陷的空腔。
    cx = side*.81-.06
    phase = rng.random()*tau

    def point(t, r, h):
        r *= 1+.11*sin(t*3+phase)+.068*cos(t*5)+.055*sin(t*8+phase)
        x = cx+(.94+.095*side)*r*cos(t)+.16*sin(t)*r
        y = .08+.29*side+(1.12+.1*side)*r*sin(t)
        return x, y, z(x, y)+h+.045*sin(6*t+phase)*r

    def crust(x, y, h):
        depth = h-z(x, y)
        crumb = k.mix("76340e", "ffe2a0", (depth-.095)*5.6)
        return k.mix(crumb, "bc5a13", (depth-.30)*11)

    cavity = .285+.093*side
    profile = [(1, -.1), (1.04, .20), (.96, .39), (.77, .34),
               (.57, .28), (cavity, .3), (.8*cavity, .16), (.57*cavity, .085)]
    _skin(k, "油条脆壳与气室", [[point(i*tau/26, r, h) for i in range(26)]
                              for r, h in profile], crust, .45)
    for i in range(9):
        a = (i+rng.random())*tau/9
        p = point(a, rng.uniform(.48, .72), .28)
        with k.place(offset=p, rot=(atan(z(0, 1)-z(0, 0)), 0, 0)):
            k.ell("油条酥孔", (0, 0, 0), (rng.uniform(.065, .16), .072, .062),
                  rng.choice(("af5715", "da8426", "b25d1f")),
                  seg=6, rings=3, rot=(0, 0, a+1.2), rough=.63)


def _filling(k, rng, z):
    for side in (-1, 1):
        _cruller(k, rng, side, z)

    def layer(t, r, height):
        x, y = r*cos(t), r*sin(t)
        return x, y, z(x, y)+height

    # 榨菜靠下，丝状肉松沿馅的外圈收拢。
    for i in range(17):
        t = rng.uniform(4.37, 6.36)
        p = layer(t, rng.uniform(1.18, 1.98), rng.uniform(.03, .16))
        k.ell("榨菜条", p, (rng.uniform(.21,.49), rng.uniform(.11,.18), .15),
              rng.choice(("8d872b", "c1a736", "778026", "dcb346", "6f651d")),
              seg=7, rings=4, rot=(0, rng.uniform(-.4,.4), t+rng.uniform(.8,2.3)),
              rough=.33, power=.48)
    for i in range(90):
        t = rng.uniform(.28, 4.5)
        r = rng.uniform(1.43-.47*sin(t), 2.11)
        h = rng.uniform(.08, .24)
        length = rng.uniform(.13, .44)
        curl = [layer(t+length*(j/3-.5), r+rng.uniform(-.13,.13),
                      (h if j else -.105)+rng.uniform(-.06,.06)) for j in range(4)]
        k.tube("肉松细丝", curl, [.019, .068, .05, .015],
               rng.choice(("f7c07e", "d88a44", "b05721", "c57632", "f1a967")),
               sides=4, rough=.68)


def _rice_half(k, rng, standing):
    length, slope = (6.04, .38) if standing else (6.47, -.45)
    phase = rng.random()*tau

    def cut(x, y):
        return length+slope*y+.025*sin(5*y+2*x)

    def shell(t, inset=0):
        r = 3.33+.055*sin(5*t+phase)+.062*cos(3*t)+.036*sin(11*t)-inset
        x, y = r*cos(t), .972*r*sin(t)
        return x, y if standing else max(-3.17, y)

    def rim(t, inset, v):
        x, y = shell(t, inset)
        return x, y, cut(x, y)*v

    def color(x, y, h):
        ivory = k.mix("e4cdaa", "fff5dc", .64+.21*sin(17*x+14*h)+.17*sin(21*y))
        return ivory if h < 1 else k.mix("9a5023", ivory, (hypot(x, y)-2.01)*4)

    profile = [(1.24, 0), (.65,.005), (.24,.048), (.07,.1), (0,.22),
               (-.027,.51), (0,.84), (.022,.974), (.12,1), (.62,1),
               (1.11,1), (1.31,.995), (1.95,1)]
    _skin(k, "粢饭团糯米层", [[rim(i*tau/46, dr, v) for i in range(46)]
                         for dr,v in profile], color, .45)

    def grain(p, rot):
        # 糯米彼此黏连，留出埋在米层里的下半粒。
        tint = rng.choice(("fff9ea", "f8e8ce", "fff2d9", "fff9e1", "f3e2c2"))
        k.ell("糯米粒", p, (rng.uniform(.238,.344), rng.uniform(.14,.18), .125),
              tint, seg=5, rings=3, rot=rot, power=.84, rough=.38)

    # 沿外皮交错铺粒，朝向随包裹方向转动而非对齐轴线。
    for col in range(38):
        t = tau*col/38
        x, y = shell(t)
        rows = round((cut(x, y)-.44)/.36)
        for i in range(rows):
            a = t+rng.uniform(-.044,.044)
            v = .039+.946*(i+.54+rng.uniform(-.26,.26))/rows
            dr = rng.uniform(-.05,.024)
            # 贴着底部逐渐收口的弧度，避免整粒陷进米坯。
            if v<.1:
                dr += .07+.17*(.1-v)/.052
            elif v<.22:
                dr += .07*(.22-v)/.12
            x, y = shell(a, dr)
            h = v*cut(x,y)
            if not standing and y < -2.96:
                continue
            grain((x, y, h), (pi/2, rng.uniform(-.92,.92), a+pi/2))

    for j, n in enumerate((39, 35, 31, 28)):
        for i in range(n):
            t = tau*(i+rng.uniform(-.33,.33))/n
            x, y = shell(t, .17+j*.298+rng.uniform(-.085,.09))
            if not standing:
                y = max(-2.93, y)
            h = cut(x, y)+rng.uniform(-.035,.034)
            with k.place(offset=(x,y,h), rot=(atan(slope),0,0)):
                grain((0,0,0), (0, 0, t+rng.uniform(.49,2.64)))
    for i in range(27):
        t = rng.uniform(0, tau)
        x, y = shell(t, -.011)
        if not standing and y < -3:
            continue
        h = rng.uniform(1.15, cut(x,y)-.45)
        k.ell("炒芝麻", (x,y,h), (.147,.074,.093),
              rng.choice(("483327","39251f","b77738")),
              seg=6, rings=3, rot=(pi/2, rng.uniform(-1.4,1.4), t+pi/2))
    angle = -.74 if standing else .39
    with k.place(rot=(0,0,angle)):
        _filling(k, rng, lambda x,y: cut(x*cos(angle)-y*sin(angle), x*sin(angle)+y*cos(angle)))
    if not standing:
        # 横卧这半还看得见背面的糯米收口。
        for i in range(55):
            a = 2.4*i+rng.uniform(-.05,.05)
            r = .34*i**.5
            grain((r*cos(a), r*sin(a), .019), (0, 0, a+rng.uniform(-1,1)))


def rice_roll(k):
    k.plate()
    rng = Random(3015)
    with k.place(offset=(-3.77, 1.02, 0), rot=(0, 0, -.37)):
        _rice_half(k, rng, True)
    with k.place(offset=(3.14, 2.95, 3.17), rot=(pi/2, 0, .19)):
        _rice_half(k, rng, False)


def _outline():
    # 刀口位于 y=0；沿三边采样，三个面包角各用一段二次曲线压圆。
    path = []
    corners = [(-7.61, 0), (7.61, 0), (0, 7.61)]

    def lerp(a, b, u):
        return tuple(x+(y-x)*u for x,y in zip(a,b))

    for i, corner in enumerate(corners):
        prev, nxt = corners[i-1], corners[(i+1) % 3]
        a = lerp(corner, prev, .052)
        b = lerp(corner, nxt, .052)
        for j in range(5):
            u = j/5
            path.append(lerp(lerp(a, corner, u), lerp(corner, b, u), u))
        count = 44 if i==0 else 26
        path.extend(lerp(b, lerp(nxt, corner, .052), j/count) for j in range(count))
    return path


def _inset(x, y, amount):
    return x*(1-amount), y+(2.97-y)*amount


def _toast(k, rng, edge, top):
    # 两条烤边与现切的浅色长边，共用轮廓防止面包皮浮起。
    phase = rng.random()*tau

    def curl(x, y):
        return .042*sin(1.81*x+.38*y+phase)+.023*cos(3.25*y+2.33*x)

    def brown(x, y, z):
        grain = .5+.23*cos(12*x+8*y+3*z)+.27*sin(5*y-13*z+phase)
        dist = 7.61-abs(x)-y
        if z < .81:
            crumb = k.mix("e4c088", "fff0cf", grain+.18)
        else:
            heat = .25+.23*sin(x+1.53*y)+.19*cos(3.7*x-2.46*y)+.42*grain
            crumb = k.mix("ffedbc", "cf7f30", heat)
        crust = k.mix("883c14", "e9a555", .24+.5*grain+.16*cos(7*z+phase))
        return k.mix(crust, crumb, (dist-.28+.15*grain)*3)

    def ring(q,h):
        row = []
        for a, b in edge:
            x, y = _inset(a,b,q)
            shift = curl(a,b)*(1-q)
            row.append((x+shift, y+.58*shift, h+curl(x,y)*min(1,h*2)))
        return row

    rows = [ring(q,h) for q,h in ((.074,0),(.019,.03),(0,.13),(-.003,.43),
                                    (0,.78),(.017,.863),(.047,.89),(.078,.89))]
    if top:
        rows.extend(ring(i/22,.89) for i in range(3,22))
    _skin(k, "吐司与焦糖烤边", rows, brown, .7)
    for _ in range(42):
        x, h = rng.uniform(-6.88,6.88), rng.uniform(.18,.71)
        size = rng.uniform(.029,.107)
        k.ell("切面气孔", (x,.58*curl(x,0),h), (size,.028,.65*size),
              rng.choice(("bb874e", "d2a46c", "e1b676")),
              seg=5, rings=3, rot=(0,rng.uniform(-1,1),0), rough=.73)
    if top:
        for _ in range(90):
            y = rng.triangular(.3,6.73,.6)
            x = (6.93-y)*rng.uniform(-1,1)
            size = rng.uniform(.026,.091)
            k.ell("烘烤麦粒", (x,y,.88+curl(x,y)), (size,size*.57,.03),
                  rng.choice(("c98a45", "e6ab5f", "ffe2a0")),
                  seg=5, rings=3, rot=(0,0,rng.random()*pi), rough=.65)


def _greens(k, rng, edge):
    # 两片相叠的叶子，根部压实、越靠叶缘越薄，交叠处卷曲。
    for level, shade in enumerate(("46791e", "719a24")):
        phase = rng.random()*tau

        def leaf(q,h):
            row = []
            for i,(x,y) in enumerate(edge):
                a = tau*i/len(edge)+phase
                fold = .58*sin(11*a)+.23*sin(21*a)+.19*sin(37*a)
                x, y = _inset(x, y, q-(.062+.076*fold+.063*cos(5*a))*(1-q))
                z = .916+.16*level+.25*fold*(1-q)**4+h
                row.append((x,y,z))
            return row

        def color(x,y,z):
            return k.mix(shade, "d6ea59", .25+.26*sin(6*x-2*y+phase)+.87*(z-1))

        _skin(k, "卷边生菜", [leaf(q,h) for q,h in ((.29,-.076),(.07,-.045),
                                                   (0,0),(.09,.051),(.36,.074))],
              color, .4)


def _tomato(k, rng):
    for sign in (-1, 1):
        cx = 2.97*sign
        offset = rng.uniform(-.22,.02)
        # 切口保留一整排胶质籽室，圆弧向三明治腹部收拢。
        path = [(cx-2.77+5.54*j/16,offset) for j in range(16)]
        path.extend((cx+2.77*cos(pi*i/18),offset+2.97*sin(pi*i/18)) for i in range(18))

        def ring(q,h):
            return [(cx+(x-cx)*q, (y-1)*q+1, h+.035*cos(2*x+sign)) for x,y in path]

        def flesh(x,y,z):
            return k.mix("ba2813","ff6840",.67-.43*cos(13*z+1)+.16*sin(5*x))

        _skin(k, "番茄片", [ring(q,h) for q,h in ((.92,1.095),(1,1.18),(1,1.45),
                                                 (.96,1.54),(.82,1.56))], flesh, .29)
        for delta in (-1.3,1.18):
            x = cx+delta
            k.ell("番茄籽室", (x,offset,1.32), (.94,.069,.149), "d13114",
                  seg=12, rings=5, rough=.25)
            for i in range(4):
                dx = (i-1.5)*.39+rng.uniform(-.11,.11)
                k.ell("番茄籽", (x+dx,offset-.053,1.326+rng.uniform(-.04,.04)),
                      (.105,.027,.043), "ffba5e", seg=6, rings=3,
                      rot=(0,rng.uniform(-.71,.71),0), rough=.31)


def _egg_salad(k, rng, edge, cx):
    phase = rng.random()*tau

    def ring(q,h):
        pts = []
        for a,b in edge:
            x,y = _inset(a,b,q)
            y += .08*sin(4*x+phase)+.086*cos(9*x+5*h)
            pts.append((x,y,h+.097*sin(x*4+y+phase)))
        return pts

    def color(x,y,z):
        return k.mix("dea130","ffe59b", .59+.29*sin(4*x+7*z)+.18*cos(7*y-9*z))

    _skin(k, "碎蛋沙拉", [ring(q,h) for q,h in ((.14,1.13),(.084,1.27),
                                             (.034,1.67),(.025,2.37),
                                             (.069,3.25),(.13,3.46))], color, .42)
    # 切口有整颗蛋的断面，两翼留不规则的碎蛋白与熟黄。
    for sign in (-1,1):
        for i in range(27):
            x = cx+sign*rng.uniform(1.74,6.29-sign*cx)
            z = rng.uniform(1.74,3.23)
            blob = (rng.uniform(.24,.54),rng.uniform(.22,.36),rng.uniform(.19,.36))
            k.ell("碎蛋块", (x,.124+rng.uniform(-.091,.1),z), blob,
                  rng.choice(("fff2d2", "f9b92e", "fff8db", "ffdb64")),
                  seg=7, rings=4, rot=(0,rng.random()*pi,.15), rough=.43, power=.64)
        side = Random(phase+sign)
        for i in range(25):
            y = side.uniform(.48,6.7)
            x = sign*(7.31-y)
            z = side.uniform(1.76,3.08)
            k.ell("边缘碎蛋", (x,y,z), (side.uniform(.22,.51),.25,side.uniform(.17,.34)),
                  side.choice(("f7d179", "ffcf52", "fff0bf", "ffdc82")),
                  seg=7, rings=4, rot=(.27,.46,-sign*pi/4), rough=.44, power=.7)
    # 切面朝 -Y，圆钝的宽头与较尖的窄头分开塑形。
    with k.place(offset=(cx,-.185,2.43), rot=(pi/2,rng.uniform(-.081,.081),0)):
        def slice_ring(r,h,yolk):
            ring = []
            for i in range(32):
                a = tau*i/32
                if yolk:
                    x,y = -.24+1.12*cos(a)*r, .821*r*sin(a)
                else:
                    x,y = 2.13*cos(a)*r, 1.137*sin(a)*r*(1-.14*cos(a))
                ring.append((x,y,h+.016*sin(4*a+phase)*r))
            return ring

        def yolk_color(x,y,z):
            t = hypot((x+.24)/1.12,y/.821)
            return k.mix("f17c06", "ffcc30", t*t+.11*sin(7*x+4*y))

        _skin(k, "溏心蛋蛋白", [slice_ring(r,h,False) for r,h in
              ((.69,-1.8),(.98,-.53),(1,-.072),(.96,0),(.83,.025))], "fff8e7", .36)
        _skin(k, "溏心蛋蛋黄", [slice_ring(r,h,True) for r,h in
              ((.99,-.031),(1,.043),(.83,.073),(.7,.063),(.53,.082),(.26,.104))],
              yolk_color, .28)


def sandwich(k):
    k.plate()
    rng = Random(4269)
    edge = _outline()
    for i, (x,y,angle) in enumerate(((-.08,-2.94,.021),(.34,-2.58,.175))):
        with k.place(offset=(x,y,4.27*i), rot=(0,0,angle), scale=(.95,.95,1)):
            _toast(k, rng, edge, False)
            _greens(k, rng, edge)
            _tomato(k, rng)
            _egg_salad(k, rng, edge, -1.55 if i else .4)
            with k.place(offset=(0,0,3.395)):
                _toast(k, rng, edge, i==1)
