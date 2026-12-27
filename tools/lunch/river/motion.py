"""同一所茶亭、同一张桌、同一趟端盘。1 单位 = 1 厘米，Z 向上。"""
from dataclasses import dataclass
from math import sin, cos, exp, radians
import numpy as np

FPS = 60
DURATION = 9.6
SPOON = np.array([-11.08, -5.7, 1.24])
DISH = np.array([0., 1.15, 1.24])
LAND = 6.85
# 手持视点水平 36 mm 门幅，避免 Blender 竖屏的传感器自动换边。
SENSOR = 36.


def ease(t, a, b):
    s = max(0., min(1., (t-a)/(b-a)))
    return s*s*(3.-2.*s)


def path(t, keys):
    """时间单调的三次轨迹；分量方向反转时才停下，过关键点不重复刹车。"""
    times = keys[:,0]
    if t <= times[0]:
        return keys[0,1:]
    if t >= times[-1]:
        return keys[-1,1:]
    i = np.searchsorted(times,t,side='right')-1
    h = times[i+1]-times[i]
    u = (t-times[i])/h

    def slope(j):
        if j==0 or j==len(times)-1:
            return 0.
        a = (keys[j,1:]-keys[j-1,1:])/(times[j]-times[j-1])
        b = (keys[j+1,1:]-keys[j,1:])/(times[j+1]-times[j])
        return np.divide(2*a*b, a+b, where=a*b>0., out=np.zeros_like(a))

    return (keys[i,1:]+(keys[i+1,1:]-keys[i,1:])*u*u*(3.-2*u)
            + h*u*(1.-u)*((1.-u)*slope(i)-u*slope(i+1)))


# 木托推过桌面而不是横穿空气；末梢很轻地顿一下。承托面不升降。
_DELIVERY = np.array([
    (4.2, 24., 11., 0.), (5.02, 24., 11., 0.), (5.61, 19.4, 8.4, -3.1),
    (6.16, 10.8, 4.25, -4.05), (6.57, 3.45, 1.2, -2.9),
    (LAND, -.24, -.04, -.95), (7.03, 0., 0., -.71), (7.48, 0., 0., -.72),
])


def delivery(t):
    x,y,yaw=path(t,_DELIVERY)
    return np.array([x,y,0.]),radians(yaw)


def mount(t, local):
    p, a = delivery(t)
    x,y,z = local
    return p + (cos(a)*x-sin(a)*y, sin(a)*x+cos(a)*y, z)


def unit(x):
    return np.asarray(x) / np.linalg.norm(x)


@dataclass(frozen=True)
class Camera:
    eye: np.ndarray
    aim: np.ndarray
    lens: float
    roll: float = 0.

    def basis(self):
        look = unit(self.aim-self.eye)
        right = unit(np.cross(look, (0.,0.,1.)))
        up = np.cross(right,look)
        c,s = cos(self.roll), sin(self.roll)
        return np.array([right*c+up*s, up*c-right*s, -look])


def frame_point(camera, point):
    x,y,z = camera.basis() @ (np.array(point)-camera.eye)
    return np.array([270.,600.]) + np.array([x,-y])*(camera.lens*540/SENSOR/-z)


def unproject(camera, xy, depth):
    x,y=xy
    scale = SENSOR/540/camera.lens
    return camera.eye + depth*(camera.basis().T @ [(x-270)*scale,(600-y)*scale,-1.])


# A 的微距起始光轴正对匙底，f/d 用来计算釉画的实际投影。
# 下列四组量为 t、相对匙心的眼点、相对匙心的注视点、焦距、滚转。
_BASIN = np.array([
    (4.30, 0.,-.006,6.32,    0.,0.,.42,         110.,0.),
    (4.44, 0.,-.27,7.10,     0.,.03,.49,        106.,-.4),
    (4.70, -.42,-2.85,10.0,  .02,.25,.69,       87.,-2.2),
    (5.01, -2.1,-8.0,12.7,  .06,.82,1.12,      76.,-4.0),
    (5.30, -3.95,-13.4,15.0,.28,1.81,1.53,     72.,-4.6),
    (5.56, -4.20,-18.4,18.4,1.72,2.58,2.60,    67.,-3.3),
    (5.92, -1.4,-23.9,23.0, 5.24,4.16,5.24,    58.,-1.2),
    (6.26, 3.70,-27.9,26.25,8.28,6.61,7.5,     54.,-.2),
    (6.64, 9.0,-30.8,25.6,  10.24,8.60,9.35,   51.,.8),
    (6.97, 12.35,-32.56,25.,10.78,9.15,10.63,     50.,1.25),
])


# B 沿水面走弧形，先抬起至窗台以上，再沿窗棂的切线下俯。
# 室内桌子、室外水面、窗格从头到尾都是同一相机的同一投影。
_CANAL = np.array([
    (2.80,-591,-1025,-75, -346,434,-98, 37.,0.),
    (3.34,-522,-828,-76, -332,395,-105, 36.,-.3),
    (3.85,-409,-613,-70, -294,302,-100, 33.,-1.8),
    (4.18,-314,-472,-49, -236,242,-78, 32.,-2.5),
    (4.50,-222,-345,-17, -116,55,2,    31.,-4.4),
    (4.85,-130,-231,18,  -30,-59,33,   31.,-4.5),
    (5.17,-63,-142,35,   -4,-63,40,    32.,-1.5),
    (5.47,-22,-85,39,    4,-13,18.5,   33.,1.1),
    (5.71,-7,-57,33,     5,-1,9.2,     36.,2.7),
    (5.99,-2.2,-41,25.6, 4,-1.2,5.1,   43.,2.1),
    (6.25,-2.9,-33.7,23., 1.6,.9,5.2,  49.,.6),
    (6.56,-2.3,-31,23.5, 1.1,3.,8.2,   51.,-.2),
    (6.97,.6,-38.,26.25, .24,3.45,11.87,50.,1.25)
])


# 用相同的机位看清一餐。窗影越过桌面时抬升，视线从匙中金叶交给热汤。
_HERO = np.array([
    (6.16,-1.1,-29.2,24.6, -.70,2.6,9.7,   53.,-.4),
    (6.57,-.7,-33.,25.95, -1.85,3.1,10.95, 49.,.5),
    (6.86,.32,-36.6,26.52,-1.64,3.4,11.75,  48.,1.),
    (7.07,1.46,-37.4,27.2,-1.56,3.62,11.85,  48.,1.3),
    (7.66,4.2,-34.8,32.5, -1.52,3.88,11.64, 50.,.89),
    (8.60,3.34,-27.8,39.6,-1.46,4.11,11.1,  53.,.1),
    (9.75,2.7,-26.1,40.8, -1.37,4.29,10.95,  53.5,0.),
])


def rig(shot,t):
    if shot=='A':
        # 让白瓷弧边在小舟收势中就从上沿出现，最后回到原来的端盘时刻。
        lead=.096*ease(t,4.30,4.45)*(1-ease(t,4.45,4.99))
        a=path(t+lead,_BASIN).copy()
        a[:3]+=mount(t,SPOON)
        a[3:6]+=mount(t,SPOON)
    elif shot=='B':
        a=path(t,_CANAL)
    else:
        raise ValueError(shot)
    b=path(t,_HERO).copy()
    b[:3]+=delivery(t)[0]*np.array([.32,.4,0.])
    b[3:6]+=delivery(t)[0]*np.array([.87,.88,0.])
    mix = ease(t,6.19,6.80)
    a = a*(1-mix)+b*mix
    j=max(0.,t-LAND)
    kick=sin(j*48.)*exp(-j*15)
    a[5]+=.23*kick
    return Camera(a[:3],a[3:6],a[6],radians(float(a[7])+.19*kick))
