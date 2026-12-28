"""折夜成席 · 折痕、摄影和接触时刻。单位 cm，桌面 z=0，+Y 朝窗，影片从 F0 起。"""
from dataclasses import dataclass
from math import cos, pi, radians, sin

from tools.gust.lens import dolly


FPS = 30
COUNT = 300
PRESS = 139
SLAP = 203
CHINA = 239
# 左右是矩形内盖，近远是尖角外盖。四壁齐落，但起盖须按叠放顺序反过来。
CLOSE = ((20, 54, 40, 72), (34, 66, 53, 85), (71, 94, 86, 108), (93, 119, 111, 135))


def ramp(f, start, end):
    u = min(1., max(0., (f - start) / (end - start)))
    return u*u*(3 - 2*u)


def pulse(f, start, peak, end):
    return ramp(f, start, peak) - ramp(f, peak, end)


@dataclass(frozen=True)
class Page:
    side: int
    angle: float
    fold: float

    @property
    def direction(self):
        return ((-1, 0), (1, 0), (0, -1), (0, 1))[self.side]

    @property
    def height(self):
        return 8.2 if self.side < 2 else 8.56

    def outline(self, lid):
        width = .36 if lid and self.side >= 2 else 9.84
        length = 9.9 if lid else self.height - .09
        return [(-9.84, .09), (9.84, .09), (width, length), (-width, length)]

    def at(self, x, y, z=0., lid=False):
        """沿纸宽 x、从本折痕向外 y、纸面法向 z，求相对匣底坐标。"""
        a = self.angle + (self.fold if lid else 0)
        dx, dy = self.direction
        offset = self.height if lid else 0
        r = 10 + offset*cos(self.angle) + y*cos(a) - z*sin(a)
        return dy*x + dx*r, -dx*x + dy*r, offset*sin(self.angle) + y*sin(a) + z*cos(a)


def page(i, f):
    up, stand, curl, close = CLOSE[i]
    open_at = 182 if i < 2 else 171
    # 扑桌前仍在加速；拍响之后只有纸尖弹，中心与墙根已经贴实。
    drop = min(1., max(0., (f-189)/(SLAP-189)))
    angle = pi/2 * (ramp(f, up, stand) - drop**2 * (2 - drop))
    fold = pi/2 * (ramp(f, curl, close) - ramp(f, open_at, open_at+11))
    fold += .113*pulse(f, SLAP, 206, 211) + .022*pulse(f, 211, 213, 215)
    return Page(i, angle, fold)


def bed(f):
    # 落印后匣身退让，慢慢浮回。先向下蓄力，抽出一口气，再整张拍上桌。
    fall = min(1., max(0., (f-180)/(SLAP-180)))
    hover = 11.3 + 2.3*ramp(f, 0, 59) - .85*ramp(f, 62, 112) + 1.2*ramp(f, 116, 158)
    hover += -.35*pulse(f, 71, 76, 84) - .5*pulse(f, 107, 111, 119)
    hover += -1.64*pulse(f, PRESS, 143, 152) - 1.17*pulse(f, 159, 167, 174) + 1.65*ramp(f, 167, 180)
    return .085 + hover*(1-fall**2)


@dataclass(frozen=True)
class Prop:
    xyz: tuple
    tilt: float
    turn: float
    size: float


def moon(f):
    # 离开江上空的第一枚弯月，跟远端尖角收回来。最后四帧是月落，不是纸盖代落。
    tip = page(3, f).at(0, 9.9, lid=True)
    follow = ramp(f, 31, 94)
    catch = ramp(f, 121, PRESS)
    x = (.97 + .45*sin(.043*f))*(1-follow)
    y = (12.25 + (tip[1] - 12.25)*follow)*(1-catch)
    z = tip[2] + .59 + 3.8*ramp(f, 4, 69) + 1.35*pulse(f, 94, 117, 137)
    hit = min(1., max(0., (f-124)/(PRESS-124)))
    z = z*(1-hit**3) + 9.04*hit**3
    scale = (1 + .54*ramp(f, 20, 83) - .30*catch)*(1-ramp(f, 165, 171))
    return Prop((x, y, bed(f)+z), radians((10+35*follow)*(1-catch)), -.08 + .31*catch, scale)


def meal(f):
    # 整碗藏在已经密合的匣内。纸扑到桌面的一拍才脱座，落地不缩碗。
    u = min(1., max(0., (f-SLAP)/(CHINA-SLAP)))
    flight = 4*u*(1-u)
    lean = .102*sin(2*pi*u)*flight
    bounce = .32*pulse(f, CHINA, 242, 246) + .044*pulse(f, 246, 247, 249)
    z = bed(f) + .24 + 7.3*flight + bounce
    return Prop((.43*flight, -.47*flight, z), lean, radians(15-17*ramp(f, 203, 242)),
                ramp(f, 144, 159))


# 帧、机位方位与俯角、目标深度处的画宽、注视点 y/z、焦距。真透视，不后期滚转。
RAIL = [
    (  0,  -4, 77, 14.6, 3.6, 11.8, 56),
    ( 23,   5, 70, 16.9, 2.7, 12.3, 55),
    ( 40,  -2, 62, 29.0, 1.6, 14.8, 52),
    ( 57, -14, 56, 37.5,-2.1, 16.0, 50),
    ( 73, -20, 52, 37.7,-2.3, 17.0, 51),
    ( 88, -15, 49, 36.6,-0.5, 19.1, 53),
    (104,   2, 45, 37.2, 2.5, 21.6, 56),
    (118,  17, 42, 35.3, 1.7, 23.5, 58),
    (131,  27, 44, 34.8, 0.4, 21.8, 58),
    (144,  34, 43, 33.8, 0.0, 19.0, 57),
    (161,  40, 37, 33.5, 0.0, 18.7, 55),
    (171,  38, 40, 35.4, 0.0, 19.6, 53),
    (183,  24, 50, 42.0, 0.0, 23.4, 49),
    (195,  11, 56, 52.0,-0.5, 15.5, 46),
    (203,   2, 55, 54.0,-1.0,  4.6, 44),
    (210,  -6, 42, 43.4, 0.0,  7.9, 43),
    (221, -18, 26, 30.6, 0.0, 11.4, 48),
    (230, -25, 19, 26.9, 0.0, 10.0, 52),
    (240, -27, 20, 25.4, 0.0,  5.9, 55),
    (248, -26, 23, 24.6, 0.0,  5.3, 56),
    (270, -14, 31, 23.3, 0.0,  5.5, 57),
    (299,  -7, 35, 22.9, 0.0,  5.6, 57),
]


@dataclass(frozen=True)
class View:
    eye: tuple
    az: float
    pitch: float
    mm: float
    focus: float

    def project(self, xyz):
        x, y, z = (u - v for u, v in zip(xyz, self.eye))
        forward = -x*sin(self.az) + y*cos(self.az)
        dist = forward*cos(self.pitch) - z*sin(self.pitch)
        k = self.mm / (36*dist)
        return (.5 + k*(x*cos(self.az) + y*sin(self.az)),
                .5 - k*(forward*sin(self.pitch) + z*cos(self.pitch))*9/16)


def camera(f):
    az, el, width, y, z, mm = dolly(f, RAIL)
    a, p = radians(az), radians(el)
    d = width*mm/36
    eye = d*sin(a)*cos(p), y-d*cos(a)*cos(p), z+d*sin(p)
    return View(eye, a, p, mm, d)
