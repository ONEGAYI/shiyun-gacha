"""鲜虾肠粉。沿长碟的 +Y 方向铺开米皮，前端露出虾仁。单位为厘米。"""
from math import cos, exp, sin, tau

from kitchen import Kitchen
from noodler import _Surface, _scallion


def _saucer(k):
    # 同一条圆角碟边缩进成平底和浅浅的豉油滩。低唇给入格机位让出前端切面。
    def rim(u, r, z):
        a, b = cos(tau*u), sin(tau*u)
        scale = r / (abs(a)**5 + abs(b)**5)**.2
        return 6.8*a*scale, 8.5*b*scale, z

    glaze, blue, gold = "edf2e7", "2c6470", "c29452"
    profile = (
        (0, -.48, glaze), (.58, -.48, glaze), (.62, -.85, glaze),
        (.65, -.89, glaze), (.69, -.89, glaze), (.71, -.53, glaze),
        (.84, -.39, glaze), (.913, -.17, glaze), (.99, .41, glaze),
        (1, .58, gold), (.991, .62, gold), (.982, .619, glaze),
        (.965, .56, glaze), (.955, .485, blue), (.947, .42, blue),
        (.94, .366, glaze), (.909, .1, glaze), (.876, 0, glaze),
        (.62, 0, glaze), (.32, 0, glaze), (0, 0, glaze),
    )
    bands = {z: tone for _, z, tone in profile}

    def porcelain(u, v):
        r, z, _ = profile[round(v*(len(profile)-1))]
        return rim(u, r, z)

    k.grid("青釉 · 虾肠碟", 64, len(profile)-1, porcelain,
           lambda x, y, z: bands[z], rough=.245)

    # 靠近边缘的一圈变薄、透出琥珀色，液面在离开碟底的地方微微拱起。
    levels = ((1., 0), (.994, .057), (.983, .078), (.955, .073),
              (.88, .073), (.70, .073), (.50, .073), (.30, .073), (0, .073))

    def pool(u, v):
        r, z = levels[round(v*(len(levels)-1))]
        a = tau*u
        return rim(u, r*(.816 + .017*sin(4*a) + .013*cos(9*a) + .009*sin(13*a)), z)

    def amber(x, y, z):
        edge = (x/5.6)**6 + (y/7.)**6
        light = .14 + .16*edge + .095*cos(2.3*x - 1.5*y) + .06*sin(4*y + .8*x)
        return k.mix("42140c", "d37a29", light + 18*(.074-z))

    k.grid("豉油 · 浅滩", 64, len(levels)-1, pool, amber, rough=.16)


# 一圈粉皮从贴盘的平底绕过虾背，在朝向镜头的一侧搭下一片软边再回到底下。
# 横距、相对高度；卷口和虾仁鼓起处共用这个截面，整条粉不拆成一颗颗米团。
_SKIN = (
    (0, 0), (-.92, 0), (-1.26, 0), (-1.45, .06), (-1.54, .17),
    (-1.57, .33), (-1.52, .54), (-1.40, .70), (-1.27, .77),
    (-1.12, .74), (-.98, .81), (-.82, .88), (-.64, .94),
    (-.43, .976), (-.22, .998), (0, 1), (.21, .99), (.42, .966),
    (.64, .93), (.82, .88), (.98, .81), (1.13, .775), (1.3, .74),
    (1.46, .67), (1.55, .57), (1.55, .5), (1.5, .46), (1.39, .445),
    (1.47, .41), (1.55, .35), (1.59, .24), (1.55, .12), (1.46, .04),
    (1.32, 0), (.95, 0),
)

# 从虾仁中央往外，粉皮在卷口向内折两道。半径比例、向外凸出的距离。
_MOUTH = (
    (0, .38), (.19, .34), (.35, .29), (.49, .18), (.57, .05), (.62, -.15),
    (.66, -.21), (.70, -.054), (.74, .035), (.79, .013), (.84, -.093),
    (.89, -.028), (.948, .052), (.988, .047),
)


def _stain(x, y, z, seed):
    # 薄汁在粉皮上一段顺褶流下，一段落在虾背旁，另有少许可从卷口吸上来。
    stream = y - 1.7*cos(seed) - .7*x + .24*sin(3*x+seed)
    drop = x - .41*sin(y+seed)
    return (.72*exp(-(stream/.36)**2 - ((x-.33)/1.21)**4)
            + .54*exp(-(drop/.31)**2 - ((y+3.4+.58*cos(seed))/.82)**2)
            + (.25+.14*cos(3.5*x+y))*exp(-((z-.21)/.17)**2))


def _roll(k, seed):
    sections = [(-5.7, r, -d) for r, d in _MOUTH]
    sections += [(11.4*(i/56-.5), 1, 0) for i in range(57)]
    sections += [(5.7, r, d) for r, d in reversed(_MOUTH)]
    shades = {}

    def surface(u, v):
        x, h = _SKIN[round(u*len(_SKIN))]
        y, r, dy = sections[round(v*(len(sections)-1))]
        tip = (y/5.7)**6
        # 虾身横卧，弯曲方向和粗细沿整条变化，虾间的粉皮自然塌下。
        i = round((y+4.57)/3.02)
        phase = seed + 2.4*i
        a = (x - .16*sin(phase))/1.19
        b = y + 4.57 - 3.02*i - .58*cos(phase)*(.5-a*a) - .36*a*sin(phase)
        shrimp = exp(-.82*a**4 - (b/(1.02+.16*a))**2)
        fold = .10*sin(4.5*x + 1.82*y + seed) + .064*cos(8.2*x - 3.7*y + sin(y))
        sway = .081*sin(1.82*y + seed) + .038*sin(3.6*y + 2.7*h)
        # 侧边松松搭下；靠近刀口时收平褶子，避免同一张皮往里折时夹穿。
        h += (1-tip)*h*(1-h)*(.50*sin(1.94*y + 2*x + seed) + .15*sin(5.4*y - x))
        belly = 1.03 + .81*shrimp + fold + .07*cos(2.9*y - seed)
        mouth = 1.44 + .06*cos(phase) - .06*x*x
        z = h*((1-tip)*belly + tip*mouth)
        x = r*(x + sway + .035*h*cos(6.3*y + x))
        z = r*z + (1-r)*.64
        # 刀口斜向镜头，薄边留一点波浪，卷内的虾肉比米皮更靠前。
        shear = (.2*x + .17*z + .066*sin(4.5*x + seed))*tip
        if r < .65:
            flesh = .34 + .36*sin(12*x - 2*z*z + seed) + .31*(.7-z)
            tone = k.mix("f57558", "ffe5cd", flesh)
            dy += .043*flesh
        else:
            # TR01 没有透明通道，同一只虾同时决定米皮的起伏与透出的节纹。
            pink = k.mix("fc947b", "ffe1cc", .35 + .26*cos(11*a + 1.8*b*b + phase))
            pearl = k.mix("e9e5d9", "fffef7", .33 + .59*h + .7*fold)
            tone = k.mix(pearl, pink, .8*shrimp**1.6*h*h if r == 1 else 0)
            tone = k.mix(tone, "aa5212", _stain(x, y, z, seed))
        point = x, y + dy + shear, z
        shades[point] = tone
        return point

    return k.grid("鲜虾肠粉", len(_SKIN), len(sections)-1, surface, lambda *p: shades[p], rough=.21)


def cheung_fun(k: Kitchen):
    with k.place(rot=(0, 0, -.82)):
        _saucer(k)
        skin = _Surface()
        for x, y, length, seed in ((-3.5, .28, .96, .6), (0, -.3, 1.045, 2.7), (3.5, .1, 1, 5.1)):
            with k.place(offset=(x, y, 0), scale=(1, length, 1)):
                skin.add(_roll(k, seed))
        # 用实际卷起的米皮承托斜切葱圈，落在虾背和两只虾间的葱不会悬在同一高度。
        for x, y in ((-3.7, -2.0), (-3.12, .8), (-3.65, 1.32),
                     (-.5, -3.45), (.23, -.7), (-.29, -.21), (.2, 2.6),
                     (3.09, -1.51), (3.69, -1.), (3.1, 2.33)):
            with k.place(scale=(1, 1, .52)):
                ring = _scallion(k, k.rng, x, y, 0, k.rng.uniform(.21, .28), k.rng.uniform(.1, .6))
            lift = max(skin(a, b)-c for a, b, c in ring.verts) - .018
            ring.verts = [(a, b, c+lift) for a, b, c in ring.verts]
