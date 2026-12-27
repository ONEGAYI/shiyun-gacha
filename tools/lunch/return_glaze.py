"""滑釉归桌：沿水纹抽离，正午碗的外腹接回原河道，金叶切出右舷。"""
from math import cos, exp, radians, sin

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import glaze as g
from studio import W, H


def _hermite(t, track):
    """关键点指定像素和每秒切速，拉焦和跟拍在过点时不刹停。"""
    for (start, a, va), (end, b, vb) in zip(track, track[1:]):
        if t <= end:
            dt = end-start
            u = max(0., (t-start)/dt)
            return (a+(b-a)*u*u*(3-2*u)
                    + dt*u*(1-u)*((1-u)*va-u*vb))
    return track[-1][1]


def flight(t):
    if t <= 4.21:
        return g.flight(t)
    # 桥下的扁舟先吃水、再顺弯切过釉面。压薄处仍保留辨认所需的金色面积。
    p = g.flight(4.21)
    v = (p-g.flight(4.209))*1000
    return _hermite(t, [
        (4.21, p, v),
        (4.41, np.array([322, 747, 89, 364, .48]), np.array([-143, 60, 65, -34, 0])),
        (4.60, np.array([302, 732, 103, 347, .66]), np.array([80, -96, 45, -68, 1.1])),
        (4.98, np.array([363, 658, 96, 338, .94]), np.array([127, -128, -88, 88, -.45])),
        (5.17, np.array([368, 637, 85, 358, .69]), np.array([-103, -16, -52, 127, -.86])),
        (5.53, np.array([235, 711, 73, 381, .84]), np.array([-172, 80, -29, -98, 1.])),
        (5.78, np.array([269, 674, 63, 341, .97]), np.array([384, 28, -45, -92, -.22])),
        (6., np.array([346, 733, 54, 344, .78]), np.array([320, 320, -32, 64, -1.])),
    ])


def _camera(t):
    # 焦点在碗正面约 0.49 高处。变焦时先跟住这条水线，然后绕开旧碗。
    scale = _hermite(t, [(4., 2600, 0), (4.32, 2420, -1700), (4.6, 1330, -4200),
                         (4.87, 588, -1470), (5.10, 353, -600),
                         (5.40, 252, -135), (5.78, 222, 0)])
    x = _hermite(t, [(4., 270, 0), (4.46, 215, -232), (4.96, 81, -280),
                     (5.25, -8, -394), (5.6, -238, -745), (5.97, -413, 0)])
    pitch = 5*g.ease(t, 4.16, 4.65) + 28*g.ease(t, 4.6, 5.68)
    front = 595 + 93*g.ease(t, 4.6, 5.66)
    y = front - scale*1.045*sin(radians(pitch))
    return x, y, scale, pitch


def _table(t, studio, x, y, scale, pitch):
    if t < 4.32:
        return Image.new('RGB', (W, H))
    # 近处随碗足，远岸只走一小段。把原匙留在原碗右下方，随后一起出框。
    k = 1-g.ease(t, 5., 6.)
    pull = 1-g.ease(t, 4.56, 5.19)
    im = studio.base(t, pan=346*k+82*pull, tilt=-122+149*k+157*pull,
                     zoom=1.20+.65*k+.81*pull, bowl=False, spoon=False, props=False)
    # 随横移从近处掠过的另一扇窗影。沿漆纹铺开，远处接回母景的斜窗光。
    if 5.08 < t < 5.91:
        u = g.ease(t, 5.08, 5.91)
        q = g.X + .76*(g.Y-731) - (780-1020*u)
        wood = .5+.5*np.cos(q*.064)
        sun = np.exp(-((q/186)**2+((g.Y-790)/208)**2))
        light = sun*(21+27*wood)*g.clip((g.Y-482)/120)*sin(u*3.14159)
        im.paste((255, 222, 150), (0, 0, W, H), Image.fromarray(g.byte(light)))
    z = scale/(385*.48)
    if x+310*z > 0 and y+78*z < H:
        studio.spoon(im, x+147*z, y+210*z, length=180*z)
    if k > 0:
        im = im.filter(ImageFilter.GaussianBlur(3.3*k))
    if x+scale*1.14 > 0:
        studio.bowl(im, x, y, scale/.48, pitch=pitch, yaw=-9*g.ease(t, 4.34, 5.36))
    return im


def _surface(studio, x, y, scale, pitch):
    """沿摄影机射线反解午餐 GLB 的回转外壁，得到正视时的河巷坐标。

    模型开头是车坯的 161 列经线。只需从下弦纹到翻沿，内胆、食物、
    足圈和切线旁的大斜率区交给原光栅器。四像素格上求交，再双线性取样。
    """
    profile = studio.noon[0][10*161:20*161:161]
    a, b = sin(radians(pitch)), cos(radians(pitch))
    u = (np.arange(0, W+1, 4, dtype='f')[None, :]-x)/scale
    v = (np.arange(0, H+1, 4, dtype='f')[:, None]-y)/scale
    depth = .87
    for _ in range(5):
        height = (depth*(a+v*b/5.65)-v)/(b-v*a/5.65)
        side = u*(1-(height*a+depth*b)/5.65)
        radius = np.interp(height+.49, profile[:, 1], -profile[:, 2]).astype('f')
        depth = np.sqrt(np.maximum(0., radius*radius-side*side))

    def up(field):
        return cv2.remap(field, *np.broadcast_arrays(g.X*.25, g.Y*.25), cv2.INTER_LINEAR)

    return up(side), up(height), up(depth)


def _glaze(im, t, studio, camera):
    side, height, depth = _surface(studio, *camera)
    a = np.arctan2(side, depth)
    # 在出桥处逐渐把前进的视差收住，不再跟老镜头仰冲向碗沿。
    clock = t if t <= 4.32 else 4.32+.23*(1-exp(-(t-4.32)/.23))
    river = g.canal(clock)
    if t < 4.34:
        spray = river.copy()
        g.wake(spray, t)
        river.paste(spray, (0, 0), Image.new('L', (W, H), round(255*(1-g.ease(t, 4.15, 4.34)))))
    bend = g.ease(t, 4.16, 4.88)
    front = 2600/(1-depth/5.65)
    # 画幅由正视投影连续过渡到沿经线的等弧长分水；水道在近景里轻轻右弯。
    mx = 270 + side*front*(1-bend) + a*(348*bend)
    my = 595 - height*(front*(1-bend)+2110*bend)
    mx -= (39 + 98*g.clip((my-580)/335)**2)*g.ease(t, 4., 4.51)*g.clip(mx/205)
    # 远天先向胎白收拢；不能把已离框的拱券或飞鸟镜像回来。
    my += 98*g.ease(t, 4.1, 4.44)*g.clip((315-my)/430)**2
    # 框外水面接续短波，不能把最后一行像素向下抻成细柱。
    my = H-1-abs(H-1-my)
    color = cv2.remap(np.asarray(river), mx, my, cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_REPLICATE)
    # 胎上留出原有的蓝金双弦纹，墨色随着釉层斜向受光而减薄。
    margin = g.ease(t, 4.32, 4.53)
    ink = g.clip((345-abs(mx-270)-margin*47)/46)
    ink *= g.clip((.315-.051*margin-abs(height+.009))/.045)
    ink *= g.clip((1.15-abs(a))/.32)
    ink *= 1-bend*(.18+.22*abs(a))
    im.paste(Image.fromarray(color), (0, 0), Image.fromarray(g.byte(255*ink)))

    # 反射的是窗格，不是贴在画幅上的闪白。高光在凸腹处展开，贴近曲边收窄。
    k = g.ease(t, 4.08, 4.57)
    window = a - .15 + .48*g.ease(t, 4.55, 5.27) - height*.29 + .38*height**2
    arch = np.exp(-((window/.086)**2+(height/.232)**4))
    mullion = g.clip((abs(window+.013)-.004)*220)*g.clip((abs(height-.062)-.006)*160)
    spec = arch*(.32+.23*mullion) + .29*np.exp(-((window-.084)/.012)**2)
    spec *= g.clip((.25-abs(height))/.053)*g.clip((.95-abs(a))/.13)
    im.paste((255, 240, 190), (0, 0, W, H), Image.fromarray(g.byte(spec*185*k)))


def _skim(im, t, x, y, width):
    """叶拖出的双股碎金在水中分叉，釉上受压，飞离后只剩零星水珠。"""
    weight = g.ease(t, 4.17, 4.38)*(1-g.ease(t, 4.79, 5.24))
    if weight <= 0:
        return
    draw = ImageDraw.Draw(im, 'RGBA')
    fold = g.ease(t, 4.38, 4.98)
    for i in range(56):
        u = (i/56+(t-4)*2.2) % 1
        branch = 1 if i % 2 else -1
        p = x-width*.26-u*(160+158*fold)+branch*(22+42*u)*(1-fold)
        v = y+20-10*fold+u*(107-38*fold)+branch*(29*u+7)+6*sin(i*12.8)
        length = 2+15*(1-u)*(1+cos(i*1.84))
        alpha = round(209*weight*(1-u))
        draw.line((p-length, v+length*.29*fold, p, v),
                  (255, 231-27*(i % 3), 105, alpha), 1+i % 3)
    for i in range(19):
        u = (i/19+2.7*t) % 1
        p = x-width*.26-u*(43+107*fold+40*cos(i))
        v = y+14-(18+19*sin(i*2.13))*sin(u*3.14)+41*u*u
        r = (1-u)*(1.4+1.25*cos(i*4))
        draw.ellipse((p-r, v-r, p+r, v+r), (255, 244, 158, int(207*weight*(1-u))))


def render(t, studio):
    t = float(t)
    if t == 4.:
        im = g.canal(t)
        g.wake(im, t)
        g.petal(im, t)
        return im
    camera = _camera(t)
    im = _table(t, studio, *camera)
    if camera[0]+camera[2] > 0:
        _glaze(im, t, studio, camera)
    x, y, width, angle, roll = flight(t)
    _skim(im, t, x, y, width)
    shadow = .3*g.ease(t, 5.14, 6.)
    g.draw_petal(im, x, y, width, angle-360, roll, shadow=shadow)
    return im
