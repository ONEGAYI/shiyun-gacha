"""三餐食器，坐标与首页一致：Y 向上，Z 朝观众，一只碗宽约 2。"""
import sys
import numpy as np
from numpy import cos, sin, pi

from check import NAMES, OUT
from glaze import shade
from kiln import Scene, TAU, ellipsoid, pipe, tilt, turn, wheel, xyz

CHILI = (232, 36, 6)
LEAF = (91, 162, 12)
BONE = (245, 232, 191)


def ring(scene, center, color, radius, rotation):
    a = np.linspace(0, TAU, 7)
    profile = np.stack([radius*(1+.22*cos(a)), radius*.39*sin(a)], axis=1)
    scene.add(wheel(profile, 14) @ rotation + center, color, (43, 18))


def noodle_bowl(scene):
    # 圈足、翻沿、收进内胆，汤面是独立的同心曲面。
    scene.add(wheel([
        (0, .034), (.374, .034), (.389, .009), (.403, 0), (.45, 0), (.467, .015),
        (.471, .042), (.468, .076), (.49, .098), (.553, .119), (.627, .159),
        (.706, .215), (.777, .286), (.838, .382), (.889, .502),
        (.933, .64), (.968, .742), (.988, .794), (1.002, .817), (1.005, .833),
        (1., .847), (.99, .854), (.978, .855), (.966, .85), (.959, .837),
        (.946, .798), (.901, .67), (.83, .46), (.768, .336), (.6, .194), (0, .155)
    ], 160), 'bowl', (3056, 742))
    scene.add(wheel([(.948, .775), (.926, .766), (.871, .762), (.65, .764),
                     (.43, .765), (.182, .766), (0, .766)]), 'broth', (1270, 268))
    # 扁圆的手拉面在汤里起伏，错开相位让每股都能挂到汤面上。
    for i in range(14):
        t = np.linspace(-.9, 5.68, 86)
        a = t + i*.27
        r = .216+.039*i+.036*sin(3*a+.33*i)+.028*sin(6*a)
        line = xyz(-.021+r*sin(a), .823 + .065*sin(3*t)+.023*sin(7*a+i*.62) +
                   .043*cos(a)-.043*r, .065+r*cos(a))
        scene.add(pipe(line, .023, 8), 'noodle', (42, 492))
    # 立起的青菜叶，手工收边和叶脉。
    for i in range(6):
        v, u = np.mgrid[0:1:12j, -1:1:11j]
        width = .131*np.sin(.02+3.09*v)**.52
        p = xyz(u*width, .744+.37*v+.066*sin(v*6)-.029*u*u*cos(v*16+i),
                .39*v+.036*sin(v*pi)+.032*abs(u)**1.6+.012*sin(u*13))
        scene.add(p @ turn(-2.05-.258*i)+[-.325, 0, -.273], 'greens', (80, 155),
                  seam=False, flip=True)
    # 半颗溏心蛋，蛋黄高出切面。
    rot = tilt(1.) @ turn(.24)
    center = [-.232, .932, -.182]
    egg = [(0, -.198), (.089, -.172), (.167, -.105), (.193, -.047),
           (.198, -.012), (.191, .006), (.145, .013), (.104, .016), (0, .013)]
    scene.add(wheel(egg, 48)*[1., 1., 1.18] @ rot+center, (255, 237, 190), (295, 126))
    scene.add(ellipsoid([.129, .046, .127], 40, 14) @ rot+center, (255, 122, 4), (175, 112))
    # 一叠斜切酱牛肉。轮廓的细小不规则处保留焦边。
    profile = [(0, -.041), (.69, -.041), (.92, -.038), (.984, -.027), (1, .003),
               (.986, .031), (.948, .039), (.836, .041), (.68, .043), (.43, .046), (0, .049)]
    for j in range(4):
        p = wheel(profile, 36)
        t = np.linspace(-pi, pi, 37)
        p *= (1 + .047*sin(t*5+j)+.025*cos(t*11))[:, None]
        p[..., 1] += .015*sin(t*3)*np.hypot(p[..., 0], p[..., 2])
        rot = tilt(.76-.08*j) @ turn(-.52+.19*j)
        scene.add(p*[.252, 1, .196] @ rot+[.298+.052*j, .952-.036*j, -.355+.176*j],
                  'pork', (316, 132))
    for i in range(37):
        x, z = scene.rng.uniform([-.71, .032], [.17, .685])
        if np.hypot(x, z) > .73:
            continue
        # 紧贴该位置最高的面条。
        y = max(.769, surface(scene, x, z))
        ring(scene, [x, y+.003, z], (CHILI, LEAF, (159, 204, 45), LEAF)[i%4],
             scene.rng.uniform(.021, .047), tilt(.77*sin(4*i)) @ turn(i))
    for i in range(26):
        x, z = scene.rng.uniform([.26, -.08], [.59, .29])
        y = surface(scene, x, z)
        scene.add(ellipsoid([.008, .004, .017], 8, 4) @ turn(i) + [x, y+.002, z],
                  BONE, (11, 12))


def surface(scene, x, z):
    # 沿竖直射线与已有网格求交；避免芝麻、葱圈悬在空中。
    result = 0
    for p, _, _, tri, _, _ in scene.parts:
        if not (p[..., 0].min() <= x <= p[..., 0].max() and p[..., 2].min() <= z <= p[..., 2].max()):
            continue
        a, b, c = p.reshape(-1, 3)[tri.T]
        ab, ac = b-a, c-a
        det = ab[:, 0]*ac[:, 2]-ab[:, 2]*ac[:, 0]
        den = np.where(abs(det) > 1e-11, det, np.inf)
        u = ((x-a[:, 0])*ac[:, 2]-(z-a[:, 2])*ac[:, 0])/den
        v = ((z-a[:, 2])*ab[:, 0]-(x-a[:, 0])*ab[:, 2])/den
        good = (u >= 0) & (v >= 0) & (u+v <= 1) & np.isfinite(den)
        heights = a[:, 1]+u*ab[:, 1]+v*ac[:, 1]
        result = max(result, heights[good].max(initial=0))
    return result


def earthenware(scene):
    scene.add(wheel([
        (0, .026), (.49, .025), (.513, 0), (.565, 0), (.586, .007), (.601, .026),
        (.634, .046), (.704, .072), (.781, .135), (.824, .211), (.852, .301),
        (.866, .396), (.858, .487), (.838, .552), (.812, .609), (.804, .643),
        (.812, .668), (.841, .682), (.849, .708), (.844, .726), (.832, .735),
        (.808, .739), (.785, .735), (.766, .724), (.762, .695), (.75, .616),
        (.706, .29), (.58, .14), (0, .12)
    ], 152), 'pot', (2960, 610))
    for side in (-1, 1):
        a = np.linspace(-1.71, 1.71, 38)
        p = xyz((.768+.253*cos(a))*side, .547+.147*cos(a), .263*sin(a))
        scene.add(pipe(p, .062+.029*(1-cos(a)), 16), 'handle', (208, 476))

    # 盖背端落在锅沿，前沿留缝。内圈返折，盖钮中央一圈小凹窝。
    profile = [
        (0, .162), (.28, .134), (.51, .082), (.678, .011), (.704, -.028),
        (.709, -.051), (.73, -.051), (.738, -.021), (.747, -.009),
        (.793, -.005), (.807, .005), (.811, .019), (.802, .033),
        (.784, .039), (.757, .047), (.735, .073), (.681, .122), (.614, .158),
        (.536, .187), (.45, .21), (.33, .231), (.216, .244), (.181, .244),
        (.17, .25), (.158, .261), (.15, .275), (.157, .291),
        (.186, .33), (.195, .359), (.194, .383), (.185, .398),
        (.161, .407), (.127, .408), (.114, .402), (.10, .389), (.078, .383), (0, .379)
    ]
    scene.add(wheel(profile, 144) @ tilt(-.121)+[0, .832, -.027], 'lid', (2944, 832))
    scene.add(wheel([(.756, .691), (.53, .686), (0, .686)]), 'broth', (603, 118))
    for i in range(9):
        a = (i-4)*.31
        center = [.597*sin(a), .704+.025*sin(12*a), .595*cos(a)]
        p = ellipsoid([.119, .117, .125], 24, 12)
        if i%3 == 0:
            scene.add(p+center, (129, 51, 12), (176, 92))
            for j in (-1, 1):
                slash = ellipsoid([.013, .011, .093], 12, 6)
                slash[..., 1] += .114-4.65*slash[..., 2]**2
                scene.add(slash @ turn(j*.74) @ tilt(.68)+center, BONE, (30, 65))
        else:
            scene.add(np.sign(p)*abs(p*8)**.54/8 @ turn(i)+center,
                      (255, 163, 47) if i%2 else (186, 66, 16), (132, 78))
    for i in range(16):
        x, z = .66*sin(i*.37), .66*cos(i*.37)
        if z < .26:
            continue
        a = np.linspace(-1, 1, 14)
        stem = xyz(a*.147, .049*cos(2*a), .032*sin(4*a))
        scene.add(pipe(stem, .027*(1-.98*a**2), 9) @ turn(i*.61)+[x, .759, z],
                  CHILI if i%2 else LEAF, (52, 98))


def spoon(scene):
    profile = [(0, 0), (.068, 0), (.115, .019), (.157, .053),
               (.18, .092), (.181, .114), (.178, .121), (.169, .124),
               (.161, .117), (.15, .091), (.12, .061), (.067, .039), (0, .035)]
    p = wheel(profile, 104)
    # 匙把与匙心同一曲面。弧长拉长的地方同时抬高背脊。
    x, y, z = np.moveaxis(p.copy(), -1, 0)
    handle = np.clip((-z-.103)/.077, 0, 1)
    p[..., 2] = z*1.34-.557*handle**2
    p[..., 1] += .135*handle**1.4
    p[..., 0] *= 1+.29*handle**4
    scene.add(p @ turn(-.626)+[.73, 0, 1.03], 'spoon', (810, 208))


def chopsticks(scene):
    for i in range(2):
        if scene.name == 'atlunch':
            origin = np.array([-.238-.095*i, 0, 1.456+.051*i])
            end = np.array([-1.34-.045*i, 0, .572+.082*i])
        else:
            origin = np.array([-1.495, 0, 1.506-.087*i])
            end = np.array([-.368-.138*i, 0, 1.112-.064*i])
        # 近端与远端锥度不同，两个端面都封口。
        length = np.linalg.norm(end-origin)
        a = np.arctan2((end-origin)[2], (end-origin)[0])
        p = wheel([(0, 0), (.028, 0), (.034, .005), (.035, .014), (.035-.017*.211/(length-.019), .225),
                   (.018, length-.005), (.014, length), (0, length)], 16)
        # 明确俯仰求和顺序，避免不同 BLAS 的乘加舍入改变贴桌的筷尖高度。
        pitch = tilt(pi/2+np.arctan(.017/(length-.019)))
        p = np.einsum('...i,ij->...j', p, pitch) @ turn(pi/2-a)
        p[..., 1] -= p[..., 1].min()
        scene.add(p+origin, 'wood', (79, 605))


def sides(scene):
    if scene.name == 'atbreakfast':
        scene.add(wheel([(0, .019), (.15, .019), (.167, 0), (.19, 0), (.198, .016),
                         (.198, .052), (.261, .112), (.308, .188), (.339, .297),
                         (.366, .381), (.365, .395), (.357, .405), (.344, .4),
                         (.327, .36), (.269, .152), (0, .091)], 72)+[-1.21, 0, -.82],
                  'cup', (1022, 337))
        scene.add(wheel([(.317, .317), (.301, .313), (.281, .313), (0, .313)], 64)
                  +[-1.21, 0, -.82], BONE, (350, 97))
        chopsticks(scene)
    elif scene.name == 'atlunch':
        spoon(scene)
        chopsticks(scene)
    else:
        spoon(scene)
        scene.add(wheel([(0, .012), (.141, .012), (.162, 0), (.19, 0), (.197, .024),
                         (.293, .082), (.352, .146), (.358, .171), (.35, .178),
                         (.337, .176), (.309, .139), (.225, .087), (0, .049)], 64)
                  +[-1.21, 0, -.72], 'saucer', (922, 237))
        scene.add(wheel([(.31, .132), (.29, .13), (0, .13)], 48)+[-1.21, 0, -.72],
                  (72, 17, 4), (268, 58))
    flowers = {
        'atbreakfast': [(1.02, .78), (.837, 1.168), (.629, 1.09)],
        'atlunch': [(.297, 1.16), (.40, 1.296)],
        'atdinner': [(-.58, 1.16), (-.729, 1.25), (-.852, 1.06), (-1., .821)]
    }
    for j, (x, z) in enumerate(flowers[scene.name]):
        p = ellipsoid([.049, .009, .076], 14, 7)
        p[..., 1] += 4*p[..., 2]**2+3*p[..., 0]**2
        p[..., 0] *= .75+p[..., 2]*4
        p[..., 1] -= p[..., 1].min()
        color = (255, 128+25*j, 132+23*j) if scene.name == 'atdinner' else (255, 207, 136)
        scene.add(p @ turn(j*1.2+.27)+[x, 0, z], color, (56, 34))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or NAMES:
        assert name in NAMES
        scene = Scene(name)
        {'noon': noodle_bowl, 'night': earthenware}.get(name, sides)(scene)
        scene.bake(shade)
