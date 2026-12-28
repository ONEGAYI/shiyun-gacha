"""江岸套色。像素坐标是 01 上刀口的位置；反算到不同纸层一次，之后交还三维摄影。"""
from math import cos, pi, sin
from random import Random

from tools.fold import score
from tools.fold.clay import ellipse
from tools.fold.vellum_stock import Cut


class Press:
    def __init__(self, c, m):
        self.c, self.m = c, m
        self.cam = score.camera(0)
        self.origin = score.bed(0) + .061

    def path(self, xy, z):
        cam = self.cam
        a, p = cam.az, cam.pitch
        result = []
        for u,v in xy:
            w, h = (u/941 - .5)*36/cam.mm, (.5 - v/1672)*64/cam.mm
            d = (cam.eye[2] - self.origin - z)/(sin(p) - h*cos(p))
            t = (cos(p) + h*sin(p))*d
            result.append((cam.eye[0] + w*d*cos(a) - t*sin(a),
                           cam.eye[1] + w*d*sin(a) + t*cos(a)))
        return result

    def cut(self, m, xy, z, floor, *, edge=None):
        self.c.stamp(m, self.path(xy, z), floor, z-floor, edge=edge or self.m.cut,
                     print_xy=xy if m in (self.m.arch, self.m.window) else None)

    def line(self, m, xy, z, width, depth=.016):
        self.c.line(m, self.path(xy,z), width, z-depth, depth)


# 远山与近岸互相咬合，层间露出真实的暗面。延伸至 01 画外，供后撤镜头看两岸。
RIDGES = (
    [(-130,629),(-80,601),(-29,650),(-5,670),(24,649),(58,654),(88,683),(105,705),
     (132,703),(167,672),(188,646),(217,613),(249,619),(273,631),(300,632),(328,622),
     (353,654),(380,684),(402,687),(429,657),(456,611),(471,602),(499,619),(518,609),
     (534,610),(568,596),(596,610),(630,653),(648,667),(679,661),(717,620),(741,613),
     (763,622),(809,582),(833,568),(856,578),(893,629),(916,638),(934,624),(991,655),
     (1033,637)],
    [(-125,713),(-78,674),(-46,682),(1,662),(24,651),(65,657),(96,702),(124,711),
     (178,731),(209,707),(252,755),(306,685),(330,667),(349,675),(373,693),(395,686),
     (414,692),(435,686),(453,695),(479,735),(506,754),(521,746),(559,684),(594,655),
     (615,659),(627,670),(642,659),(677,645),(715,679),(751,703),(802,726),(842,685),
     (876,661),(897,668),(927,646),(958,631),(997,668),(1048,697)],
    [(-127,685),(-101,711),(-62,696),(-16,728),(23,720),(47,738),(72,757),(110,769),
     (146,789),(193,786),(230,773),(271,799),(305,785),(348,825),(382,799),(412,734),
     (429,726),(455,729),(492,756),(538,752),(568,767),(598,805),(624,821),(653,802),
     (702,788),(744,759),(790,717),(808,713),(833,733),(856,757),(894,747),(930,727),
     (1017,702),(1051,722)],
)


def mountains(p):
    rng = Random(739)
    m = p.m
    for j, course in enumerate(RIDGES):
        z = .097 + .128*j
        ridge = []
        for (x,y), (u,v) in zip(course,course[1:]):
            n = max(1, round((u-x)/7))
            for i in range(n):
                ridge.append((x+(u-x)*i/n, y+(v-y)*i/n + rng.uniform(-2.4,2.4)))
        ridge.append(course[-1])
        path = p.path(ridge, z)
        # 山根在桥洞之后，不能压到江面上。
        p.c.stamp(m.hills[j], [(path[0][0],1.99), *path, (path[-1][0],1.99)],
                  .003, z-.003, edge=m.smoke)
        p.c.line(m.blush, path, .031 if not j else .021, z-.002, .013)
    for j,(u,v,w) in enumerate(((-104,570,165),(-33,594,178),(-31,613,246),
                                 (201,558,355),(310,539,403),(654,487,284),
                                 (570,481,227),(959,557,75))):
        cut = [(u,v),(u+.46*w,v-.048*w),(u+w,v-.087*w),(u+.63*w,v-.044*w)]
        z = .043+j*.007
        p.cut(m.cloud, cut, z, .007)
        p.line(m.silver,cut[:3],z+.003,.014,.006)


def gate(p):
    m = p.m
    p.cut(m.arch, [(320,853),(376,828),(428,855),(449,851),(494,867),(567,841),
                   (616,860),(645,849),(642,950),(311,961)], .525, .006, edge=m.soot)
    p.cut(m.window, [(434,920),(517,919),(518,949),(435,951)], .551, .52, edge=m.soot)


def town(p):
    m = p.m
    # 塔的四层柱身与各道飞檐分刀，灯窗另嵌一层发光薄纸。
    for points in (
        [(150,694),(240,691),(258,980),(166,984)],
        [(670,701),(755,699),(776,960),(679,965)],
    ):
        p.cut(m.arch, points, .525, .006, edge=m.soot)
    roofs = (
        [(120,674),(133,678),(153,673),(171,663),(193,646),(211,658),(236,671),
         (254,677),(263,670),(258,687),(244,696),(225,701),(144,706),(130,695)],
        [(107,746),(121,750),(154,741),(191,726),(228,739),(260,744),(275,738),
         (262,756),(241,767),(137,774),(117,761)],
        [(99,813),(130,819),(164,804),(193,793),(220,805),(267,820),(287,811),
         (274,832),(256,842),(131,851),(114,833)],
        [(190,869),(219,881),(239,889),(261,893),(280,891),(298,879),
         (271,914),(225,923),(191,922)],
        [(643,688),(656,693),(678,687),(699,674),(711,665),(737,676),(766,685),
         (783,679),(775,696),(757,709),(675,718),(653,705)],
        [(636,762),(655,765),(686,754),(716,739),(750,751),(781,757),(800,751),
         (788,770),(768,782),(663,791),(647,778)],
        [(631,841),(653,846),(690,829),(721,813),(756,822),(783,830),(807,824),
         (777,856),(670,875),(644,860)],
    )
    for index, edge in enumerate(roofs):
        z = .668 + (index%4)*.009
        p.cut(m.arch, edge, z, .512, edge=m.soot)
        p.line(m.ochre, edge[:(9,7,7,6,8,7,7)[index]], z+.01, .021)
    for x,y in ((195,609),(706,617)):
        p.cut(m.arch, [(x-12,y+47),(x-2,y),(x+3,y),(x+6,y+22),(x+17,y+53)], .617, .004)
        p.cut(m.ochre, ellipse(x,y,5,6,16), .668, .574)
    for left,top,right,bottom in (
        (159,709,227,738),(153,780,236,812),(196,853,244,886),(197,933,231,970),
        (681,721,750,752),(682,794,763,830),(681,877,766,914),
    ):
        p.cut(m.window, [(left,top),(right,top-1),(right+1,bottom-2),(left+1,bottom)],
              .551, .52, edge=m.soot)


def bridge(p):
    m = p.m

    def arch(rx, ry, center=998, span=1.):
        return [(478+rx*cos(a), center - .031*rx*cos(a) - ry*sin(a))
                for a in (pi*(.5+span*(i/64-.5)) for i in range(65))]

    # 轮廓绕拱洞一周，不用一张不透明的桥景堵住水路。
    outer = arch(262,123)
    inner = arch(153,88)
    p.cut(m.arch, outer+inner[::-1], .952, .008)
    p.line(m.blush, inner, .967, .043, .027)
    p.line(m.ochre, outer, .974, .083, .032)
    rail = arch(266,141,span=.819)
    p.line(m.cut, rail, .938, .103, .046)
    p.line(m.ochre, rail, .959, .065, .029)
    p.line(m.blush, [(x,y-1.7) for x,y in rail], .967, .029)
    for x,y in ((233,938),(277,908),(332,877),(399,860),(477,852),
                (555,855),(625,871),(686,896),(724,927)):
        foot = 998 - .031*(x-478) - 123*(1-((x-478)/262)**2)**.5
        width = 5.6 - abs(x-477)*.006
        post = [(x-width,foot+3),(x-width,y),(x-.75*width,y-4),(x,y-6),
                (x+.75*width,y-4),(x+width,y),(x+width,foot+3)]
        p.cut(m.ochre, post, .985, .903)
        p.line(m.blush, post[:5], .996, .023)


def quays(p):
    m = p.m
    # 01 画幅外的岸灯只在拉开后出现。沿堤分片，近处可见竖向切口。
    for points in (
        [(-130,706),(33,795),(39,1080),(-130,1160)],
        [(864,761),(1070,646),(1102,1100),(872,1009)],
    ):
        p.cut(m.bank, points, .746, .007, edge=m.soot)
        p.line(m.ochre, points[:2], .755, .045)
    for i,points in enumerate((
        [(0,770),(93,807),(101,1057),(0,1097)],
        [(65,834),(195,854),(198,993),(65,1063)],
        [(869,761),(940,737),(940,1051),(883,1020)],
        [(761,825),(893,794),(913,1017),(772,975)],
    )):
        z = .801 + .077*(i%2)
        p.cut(m.arch, points, z, .005, edge=m.soot)
        p.line(m.ochre, points[:2], z+.014, .025)
    p.cut(m.arch,[(89,806),(154,837),(198,854),(160,855),(86,836)],.868,.742)
    for points in ([(-131,1156),(57,1063),(220,982)], [(740,968),(933,1040),(1101,1101)]):
        p.line(m.soot, points, .922, .16, .09)
        p.line(m.cut, [(x,y-4) for x,y in points], .93, .075)
    for x,y,top in ((-76,1047,742),(22,991,781),(129,936,845),
                    (838,914,810),(964,949,710),(1036,991,682)):
        p.line(m.ochre, [(x-3,top),(x,y+66)], .918, .041, .049)
        outline = ellipse(x,y,18,25,28)
        p.cut(m.window if 0<x<941 else m.lights, outline, .989, .897, edge=m.ochre)
        p.cut(m.wire, [(x-5,y+25),(x+5,y+25),(x+6,y+32),(x-6,y+32)], .945, .91)


def village(bottom, m):
    c = Cut()
    p = Press(c,m)
    sections = []
    for cut in (mountains,gate,town,quays,bridge):
        start = len(c.points)
        cut(p)
        sections.append(slice(start,len(c.points)))
    city = c.build('江岸', bottom)
    city.location.z = .061
    # 收平后碗体遮了主灯，只给压回纸面的楼檐和金边补一点反照。
    for ink,power in ((m.arch,1.),(m.ochre,1.45),(m.blush,.70)):
        coat = ink.copy()
        city.data.materials[c.materials.index(ink)] = coat
        coat.cycles.emission_sampling = 'NONE'
        nodes = coat.node_tree
        bs = next(n for n in nodes.nodes if n.type=='BSDF_PRINCIPLED')
        nodes.links.new(bs.inputs['Base Color'].links[0].from_socket,bs.inputs['Emission Color'])
        gain = bs.inputs['Emission Strength']
        for f,value in ((136,0.),(143,power)):
            gain.default_value = value
            gain.keyframe_insert('default_value',frame=f+1)
    return city, sections


def ripples(city, m):
    """两侧三两列灯，桥下只一道金色落水；长短、亮暗、两面接光均不同。"""
    rng = Random(25)
    layers = [Cut() for _ in range(6)]
    for j,x in enumerate((-7.31,-5.64,-4.05,-1.2,-.05,.86,3.91,5.36,6.96)):
        y = 1.42 - (max(0, abs(x)-3.9)*.62)
        n = 0
        while y > (-.39 if j == 4 else -9.43):
            c = layers[(n+3*j)%6]
            u = x + .041*y + .09*sin(y*2.3+j) + rng.uniform(-.19,.19)
            scale = rng.uniform(.28,1.12)
            w = scale*rng.uniform(.21,.53)
            h = scale*rng.uniform(.042,.084)
            v = y + rng.uniform(-.044,.044)
            a = [(u-w,v),(u-.41*w,v+.86*h),(u+.39*w,v+.79*h),
                 (u+w,v+.15*h),(u+.18*w,v-h),(u-.34*w,v-.83*h)]
            if j in (3,5):
                ink = rng.choice((m.silver,m.cloud))
            else:
                ink = m.gold[1 if j==4 else rng.randrange(3)]
            c.stamp(ink, a, .004, .047+rng.random()*.027, edge=m.ochre)
            # 箔片沿长边轻轻翘起，不能所有碎光都是一个朝向的亮点。
            slope = rng.uniform(-.52,.52)
            for i in range(len(c.points)-len(a),len(c.points)):
                a0,b0,z0 = c.points[i]
                c.points[i] = (a0,b0,z0+slope*(b0-v))
            n += 1
            y -= rng.uniform(.158,.386) * ((1-.049*y) if j!=4 else .66)
    return [c.build('浮光', city) for c in layers]
