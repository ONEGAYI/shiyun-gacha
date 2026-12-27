"""釉下彩、火痕、食材纹路与窗格高光，按表面位置和法向烘焙。"""
import numpy as np
from numpy import cos, sin, exp
from PIL import Image

import rice_spoon
from ink import canal
from kiln import turn, unit, xyz


def noise(rng, shape, cell):
    h, w = shape
    src = rng.standard_normal((2+h//cell, 2+w//cell)).astype('f')
    return np.array(Image.fromarray(src).resize((w, h), Image.Resampling.BICUBIC))


def blend(a, b, t):
    return a + (np.asarray(b)-a)*np.clip(t, 0, 1)[..., None]


def band(v, center, radius, soft=.0015):
    return np.clip((radius-abs(v-center))/soft+.5, 0, 1)


def porcelain(kind, pos, n, grain):
    x, y, z = np.moveaxis(pos, -1, 0)
    ink = np.array([13, 45, 93])
    body = np.array([248, 244, 222])
    gilt = np.array([239, 170, 74])
    if kind == 'bowl':
        a = np.arctan2(x, z) + grain*.0008
        t = y + .0012*grain
        wrap = ((1.5*a/np.pi+.47)*1536).astype(int) % 1536
        h = np.clip((.755-t)*674, 0, 369).astype(int)
        painting = canal()[h, wrap] * band(t, .482, .265, .04) * (n[..., 1] < .25)
        rim = (band(t, .047, .011) + band(t, .155, .009) + band(t, .19, .004) +
               band(t, .771, .005) + band(t, .794, .011))
        body = blend(body, ink, painting*1.24+rim)
        return blend(body, gilt, band(t, .851, .004)+.6*band(t, .173, .003))
    if kind == 'spoon':
        u, _, v = np.moveaxis((pos-[.73, 0, 1.03]) @ turn(.626), -1, 0)
        dye = rice_spoon.border(u, v, n[..., 1] > 0, grain)
        # 匙心的折枝梅，侧枝与弦纹之间留白。
        plum = .81*band(u-.063*sin(v*16), 0, .0027)*band(v, -.006, .133)
        plum += .69*band(u+.071*sin(16*v), 0, .0021)*band(v, .034, .035)
        for xx, yy, r in ((.049, .048, .043), (-.05, -.051, .037), (-.061, .066, .023)):
            a = np.arctan2(u-xx, v-yy)
            d = np.hypot(u-xx, v-yy)/r
            plum += band(d, .63, .24+.19*cos(5*a), .12) + (d < .17)
        return blend(body, [14, 62, 132], dye+plum*(n[..., 1] > .4))
    cy = .403 if kind == 'cup' else .177
    a = np.arctan2(x+1.21, z+(.82 if kind == 'cup' else .72))
    t = y/cy
    dye = (band(t, .13, .026) + band(t, .67, .02) + band(t, .91, .018) +
           band(t, .79+.063*np.arcsin(sin(22*a)), .028))
    return blend(blend(body, ink, dye), gilt, band(t, .994, .012))


def shade(scene, kind, p, n, ao):
    rng = scene.rng
    night = scene.name in ('night', 'atdinner')
    x, y, z = np.moveaxis(p, -1, 0)
    shape = x.shape
    v, u = np.mgrid[0:1:complex(shape[0]), 0:1:complex(shape[1])]
    grain = rng.standard_normal(shape)
    cloud = noise(rng, shape, 9)
    speck = noise(rng, shape, 3)
    rough = .037
    gloss = .73
    if isinstance(kind, tuple):
        color = np.array(kind) + (grain*3+speck*5)[..., None]
        gloss = .52
    elif kind in ('bowl', 'spoon', 'cup', 'saucer'):
        color = porcelain(kind, p, n, speck) + (grain*2.4+cloud*3)[..., None]
        gloss, rough = .72, .007
    elif kind in ('lid', 'pot', 'handle'):
        base = np.array([37, 21, 22])
        lava = [160, 42, 12] if kind == 'lid' else [127, 58, 20]
        level = (grain*.057 + speck*.071 + cloud*.066 + noise(rng, shape, 41)*.103)
        if kind == 'pot':
            level += .18+.36*exp(-((y-.105)/.071)**2)+.17*sin(9*y-3.7)
            level += .045*sin(153*y+sin(13*x))
        elif kind == 'lid':
            level += .53+.15*sin(v*27)-.38*band(v, .38, .05, .06)
        else:
            level += .33
        color = blend(base, lava, level)
        color = blend(color, [230, 139, 59], (grain > 1.98)*.59)
        rough = .023 if kind == 'lid' else .048
        gloss = .99 if kind == 'lid' else .88
    elif kind == 'broth':
        color = blend(np.array([172, 54, 4]), [253, 188, 36], .53+cloud*.37+grain*.03)
        gloss = .84
    elif kind == 'noodle':
        color = np.array([255, 193, 74]) + (cloud*5+grain*3)[..., None]
        ao = ao*.73
        gloss = .58
    elif kind == 'pork':
        phase = 91*y+7*sin(12*x)+z*19+.9*cloud+.4*speck
        t = .50+.19*sin(phase)+.14*speck+grain*.06
        color = blend(np.array([109, 24, 6]), [216, 102, 32], t)
        color = blend(color, [250, 176, 98], .56*band(sin(phase), .94, .084, .11))
        color = blend(color, [255, 180, 97], .6*band(v+.019*cloud, .644, .022, .03))
        color = blend(color, [85, 17, 4], .8*band(v, .43, .083, .064))
        gloss = .76
    elif kind == 'greens':
        ridge = abs(sin(22*u+v*.8))
        color = blend(np.array([23, 78, 10]), [148, 209, 36], (.5+speck*.06-ridge*.27+v*.38))
        color = blend(color, [236, 249, 128], (1-v)*1.2-.4+band(u, .5, .04, .08)*(1-v))
    elif kind == 'wood':
        color = blend(np.array([72, 12, 5]), [171, 57, 17], .47+.19*cloud+.18*sin(105*u+2*v)+grain*.08)
        color = blend(color, [252, 165, 49], band(v, .066, .016)+band(v, .10, .004))
        rough = .009
    else:
        raise ValueError(kind)

    # 暮色里保留冷蓝天光；台面反射和右侧暖窗分别照亮阴面与高光带。
    eye = unit(np.array([0, 2.10, 4.5])-p)
    fresnel = (1-np.clip((n*eye).sum(-1), 0, 1))**3
    normal = unit(n + rough*xyz(grain+.67*cloud, speck+.72*grain, cloud))
    reflected = 2*(normal*eye).sum(-1, keepdims=True)*normal-eye
    rx, ry, rz = np.moveaxis(reflected, -1, 0)
    angle = np.arctan2(rx, rz)
    key = np.maximum(0, n @ unit(np.array([.82, .98, .44])))
    sky = np.maximum(0, n @ unit(np.array([-.8, .48, .38])))
    light = (.62 + .37*key + .21*sky + .07*n[..., 1])
    if night:
        light = .44 + .52*key + .22*sky + .11*n[..., 1]
    light *= 1-.47*np.exp(-y/.083)
    tone = blend(np.array([.76, .88, 1.]), [1.13, 1.02, .93], .31+.67*key)
    if night:
        tone = blend(np.array([.76, .81, 1.08]), [1.34, .91, .61], .21+.81*key)
    rgb = color*light[..., None]*tone
    spec = xyz(10+4*ry, 11+6*ry, 15+9*ry)
    for az, elev, tint, power in ((1.34, .22, [255, 133, 41] if night else [255, 220, 151], 1.),
                                  (-1.03, .40, [109, 166, 255] if night else [196, 236, 255], .64),
                                  (-2.75, .42, [155, 180, 255] if night else [255, 245, 199], .82)):
        da = (angle-az+np.pi) % (2*np.pi)-np.pi
        dv = ry-elev
        d = (da/.32)**2+(dv/.33)**2
        panes = band(da, 0, .305, .056)*band(dv, 0, .215, .04)
        bars = band(np.sin(da*19+1.2), 0, .21, .2) + band(np.cos(dv*22), 0, .21, .2)
        glow = (.53*panes*(1-.69*np.minimum(1, bars)) + .31*exp(-d*.41) + .98*exp(-d*4.1))
        spec += np.array(tint)*(glow*power)[..., None]
    spec += np.array([239, 151, 66] if night else [255, 242, 193])*fresnel[..., None]*.52
    return (rgb + gloss*spec*(1-ao)) * (1-.72*ao)
