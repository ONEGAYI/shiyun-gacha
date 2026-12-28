"""《影先开席》——画面与拟音统一按 30 fps、从零起的摄影表。"""
from math import cos, radians, sin

import cv2
import numpy as np


def _ease(f, a, b):
    q = min(1., max(0., (f-a)/(b-a)))
    return q*q*(3-2*q)


def _pulse(f, a, b, c):
    return _ease(f, a, b)*(1-_ease(f, b, c))


def _track(keys):
    """各维遇到掉头/停顿才刹车。逐帧插值先烘好，长尾回查旧姿态也不依赖播放顺序。"""
    a = np.array(keys, 'f')
    ts = a[:, 0].astype(int)
    v = a[:, 1:]
    slope = np.diff(v, axis=0)/np.diff(ts)[:, None]
    speed = np.zeros_like(v)
    s, t = slope[:-1], slope[1:]
    np.divide(2*s*t, s+t, where=s*t > 0, out=speed[1:-1])
    positions = []
    for i, n in enumerate(np.diff(ts)):
        q = np.arange(n)[:, None] / n
        xy = v[i] + (v[i+1]-v[i]) * (3-2*q)*q*q
        xy += n*q*(1-q)*((1-q)*speed[i]-q*speed[i+1])
        positions.append(xy)
    return np.vstack([*positions, v[-1]]).astype('f')


# 笔肚的位置、半径、歪头角与脸的朝向。前段碗不动，只画地上的影。
_INK = _track([
    (0,   469, 1040, 202, 118, 14,  0),
    (23,  487, 1060, 202, 122, 14,  0),
    (27,  476, 1026, 187, 120, 14,  0),
    (33,  492, 1081, 179, 108, 13, -.1),
    (43,  510, 1061, 112,  96,  9, -.5),
    (49,  552, 1114, 103,  67, 14, -.7),
    (55,  475, 1026,  83,  95, 30, -.8),
    (60,  420, 1098, 103,  50,  0, -.8),
    (65,  404, 1060,  81,  79, -6, -.7),
    (69,  371, 1080,  91,  64, -9, -1),
    (73,  381, 1062,  81,  80,  3, -.8),
    (77,  350, 1086,  90,  60,-12, -1),
    (83,  360, 1065,  81,  82, -2, -.8),
    (89,  415, 1105, 115,  45,  3, -.9),
    (93,  362, 1025, 117,  53, 47, -1),
    (98,  237,  971,  83,  74,  0, -.6),
    (103, 153, 1054, 100,  58,-54, -.5),
    (106, 139, 1125, 114,  28, -3, -.2),
    (110, 121, 1125, 100,  32,  0, -.1),
    (116, 124, 1110,  94,  43,  0,  0),
    (121, 130, 1061,  68,  92,  4,  .1),
    (126, 131, 1076,  82,  76, 10,  .8),
    (133, 170, 1044,  74,  88, 19,  1),
    (140, 144, 1093,  86,  58,  1,  .7),
    (145, 131, 1111,  97,  41, -8,  .9),
    (149, 128,  919,  49, 117,  1,  .7),
    (154, 163,  562,  57, 101, 16,  .6),
    (159, 248,  343,  73,  90, 31,  .5),
    (163, 355,  279,  94,  86, 39,  .6),
    (166, 440,  302,  93,  75, 47,  .7),
    (171, 566,  446, 110,  57, 54,  .7),
    (176, 629,  722, 119,  43, 86,  .8),
    (179, 581,  877, 109,  41,146,  .9),
    (182, 376,  897,  93,  23,183,  1),
    (184, 360,  844,  26,  10,191,  1),
])


def _tint(im, mask, color):
    cv2.multiply(im, cv2.cvtColor(255-mask, cv2.COLOR_GRAY2BGR), im, scale=1/255)
    _glow(im, mask, color)


def _glow(im, mask, color):
    cv2.add(im, cv2.merge([cv2.convertScaleAbs(mask, alpha=c/255) for c in color]), im)


def _room(table):
    # 桌面留 48px 俯仰余量，换角时器、灯光、木纹一起动，不推大器沿。
    wall = cv2.resize(table, (720, 1328)).astype('f')
    y, x = np.ogrid[-48:1280, :720]
    plane = np.clip((y-468)/145, 0, 1)
    wall[:661] += (cv2.GaussianBlur(wall[:661], (0, 0), 3.8)-wall[:661])*(1-plane[:661, :, None])
    falloff = ((x-350)/530)**2+((y-795)/1140)**2
    # 暮色从窗里斜切进来，留一条可读深色剪影的暖舞台。
    distance = x-.61*(y-1100)
    lattice = np.interp(distance,
                        [-120, -56, 52, 74, 122, 147, 335, 452, 488, 571, 631, 720, 795],
                        [0, .36, .36, .19, .18, .66, .59, .12, .1, .42, .39, .11, 0])
    key = np.exp(-((y-1060)/370)**2)
    wash = (lattice*.45+.55)*plane*key
    wall *= (.77+.11*plane-.33*falloff)[:, :, None].clip(.43, 1)
    wall += np.array([14, 9, 6], 'f') + wash[:, :, None]*[8, 38, 71]
    warm = wall.copy()
    pool = np.exp(-((x-360)/359)**2-((y-736)/333)**2)
    warm *= 1 + pool[:, :, None]*.24
    warm += pool[:, :, None]*[0, 17, 46]
    return tuple(np.clip(im, 0, 255).astype('uint8') for im in (wall, warm))


def _glint(im, f):
    if f <= 31 or f >= 130:
        return
    # 一瓣余晖有个极亮的心，蹿逃时沿木纹擦成长条。
    flee = _ease(f, 94, 111)
    hide = _ease(f, 111, 130)
    x = 143+196*flee+25*hide+4*sin(f*.16)
    y = 1116-94*flee-142*hide+3*cos(f*.15)
    reach = 1+_pulse(f, 94, 102, 111)
    strength = _ease(f, 31, 61)*(1-hide)*(.93+.07*cos(f*.32))
    mat = np.zeros((256, 360), 'uint8')
    point = (round(.5*x), round(.5*(y-768)))
    cv2.ellipse(mat, point, (round(38*reach), 17), -19, 0, 360, 255, -1, cv2.LINE_AA)
    cv2.ellipse(mat, (point[0]-27, point[1]+15), (13, 3), -19, 0, 360, 180, -1, cv2.LINE_AA)
    roi = im[768:]
    for src, blur, color in ((cv2.resize(mat, (90, 64)), 7, (2, 77, 234)),
                             (mat, 4, (11, 71, 162))):
        mask = cv2.resize(cv2.GaussianBlur(src, (0, 0), blur), (720, 512))
        _glow(roi, mask, [c*strength for c in color])
    mat.fill(0)
    cv2.ellipse(mat, point, (round(23*reach), 8), -19, 0, 360, 255, -1, cv2.LINE_AA)
    cv2.ellipse(mat, (point[0]-17, point[1]+11), (9, 2), -19, 0, 360, 207, -1, cv2.LINE_AA)
    core = cv2.convertScaleAbs(cv2.GaussianBlur(mat, (0, 0), 1.25), alpha=strength)
    _tint(roi, cv2.resize(core, (720, 512)), (152, 247, 255))


def _project(im, f):
    # 贴桌时下面只压一口接触影；飞离后光区变虚变窄，随着本体往碗底跑。
    if not 51 < f < 182:
        return
    x = _INK[f, 0]
    height = max(_pulse(f, 51, 55, 60)*.37, _pulse(f, 89, 98, 106)*.54,
                 _pulse(f, 145, 163, 182))
    y = 1141-240*_ease(f, 145, 182)
    mat = np.zeros((244, 360), 'uint8')
    cv2.ellipse(mat, (round(x*.5), round((y-792)*.5)), (round(54-23*height), 15),
                0, 0, 360, round((172-83*height)*_ease(f, 51, 58)), -1)
    _tint(im[792:], cv2.resize(cv2.GaussianBlur(mat, (0, 0), 5+height*9),
                               (720, 488)), (50, 21, 18))


def _stroke(mat, xy, widths, color):
    """沿中心线两侧扫出一笔有提按的墨迹。"""
    dx, dy = np.gradient(xy, axis=0).T
    normals = np.column_stack((-dy, dx))*(widths/np.maximum(1., np.hypot(dx, dy)))[:, None]
    p = np.concatenate((xy+normals, (xy-normals)[::-1]))
    cv2.fillPoly(mat, [np.rint(p*16).astype('i')], color, cv2.LINE_AA, 4)


def _tail(f):
    """影子先和碗足藕断丝连；离地时把相同的一笔拉作飞白。"""
    x, y, w, h, _, _ = _INK[f]
    q = np.linspace(0, 1, 61)
    u = 1-q
    # 笔尖绕后，扑空后先于眼睛转向，卷成一张弓。
    r = _ease(f, 107, 134)
    flex = _pulse(f, 118, 141, 149)
    b = 40*sin(f*.21)
    back = np.array([x+1.3*w-2*r*w, y+35-25*r])
    tip_y = y-112-flex*65+25*sin(f*.32)+87*_pulse(f, 90, 98, 107)
    tip = np.array([min(674, x+172+b)-r*125, tip_y])
    bend = np.array([min(690, x+192)-r*316, y-42-flex*194])
    curve = (u**3)[:, None]*[x, y] + (3*u*u*q)[:, None]*back
    curve += (3*u*q*q)[:, None]*bend + (q**3)[:, None]*tip
    width = (h*.7+10*flex)*u*u + 15*np.sin(1.3*np.pi*q)**2*u
    if f < 56:
        root = np.column_stack([x+(360-x)*q**1.35, y+(841-y)*q])
        curve += (root-curve)*(1-_ease(f, 48, 56))
    elif f > 145:
        # 只回看起跳后的轨迹，勿把起跳前的回身也画进飞行弧线。
        age = min(14, f-145)*q*(1-_ease(f, 180, 185))
        hist = np.column_stack([np.interp(f-age, np.arange(f+1), c) for c in _INK[:f+1, :2].T])
        hist[1:-1] += .25*np.diff(hist, n=2, axis=0)
        k = _ease(f, 145, 149)
        curve += (hist-curve)*k
        width += (min(58, min(w, h)*.88)*u**1.65-width)*k
    return curve, width


def _face(im, f):
    # 两粒带釉光的米；在第二次闻到香气时张圆，扑空后挤成一线。
    x, y, w, h, angle, turn = _INK[f]
    a = radians(angle)

    def at(i, j):
        return round(x+i*cos(a)-j*sin(a)), round(y+j*cos(a)+i*sin(a))

    look = _ease(f, 30, 35)*(1-_ease(f, 171, 176))
    look *= 1-.98*max(_pulse(f, 39, 40, 43), _pulse(f, 75, 77, 81),
                      _ease(f, 102, 105)*(1-_ease(f, 114, 120)), _pulse(f, 138, 145, 149))
    direction = 2*_ease(f, 117, 122)-1
    pitch = .5-1.45*_ease(f, 115, 123)+1.65*_ease(f, 154, 165)
    for side in (-1, 1):
        i = turn*w*.42+side*min(w*.265, 28)
        j = h*(-.05+pitch*.22)
        rx = max(3, min(14, w*.166)*(1-.18*side*turn))
        ry = (min(23, h*.29)*(1+.24*_pulse(f, 118, 121, 130)))*look
        tilt = angle - side*9
        cv2.ellipse(im, at(i, j), (round(rx), round(ry+2)), tilt, 0, 360,
                    (118, 206, 254), -1, cv2.LINE_AA)
        if ry > 6:
            cv2.ellipse(im, at(i-.8, j-1), (round(.91*rx), round(ry)), tilt, 0, 360,
                        (196, 250, 255), -1, cv2.LINE_AA)
            px, py = i+.42*rx*direction, j+.32*ry*pitch
            cv2.ellipse(im, at(px, py), (round(.57*rx), round(ry*.6)),
                        tilt, 0, 360, (39, 23, 34), -1, cv2.LINE_AA)
            cv2.circle(im, at(px-2, py-ry*.23), 2, (247, 253, 255), -1, cv2.LINE_AA)
        if 44 <= f < 169:
            cv2.ellipse(im, at(i+.10*w*side, j+.31*h), (7, 2),
                        tilt, 0, 360, (76, 94, 171), -1, cv2.LINE_AA)


def _ink(im, f):
    x, y, w, h, angle, _ = _INK[f]
    awake = _ease(f, 24, 44)
    theta = np.linspace(0, 2*np.pi, 97)
    # 毛笔式团子：底部略丰，一边探鼻尖，边缘小起伏随头摆动。
    rho = 1 + awake*(.056*np.sin(3*theta+.02*f) + .023*np.sin(5*theta-.15*f))
    sniff = max(_pulse(f, 65, 69, 72), _pulse(f, 73, 77, 80))
    dx = w*rho*np.cos(theta) - 17*sniff*np.exp(-30*(theta-np.pi+.15)**2)
    dy = h*rho*np.sin(theta)
    a = radians(angle)
    body = np.column_stack([x+dx*cos(a)-dy*sin(a), y+dy*cos(a)+dx*sin(a)])
    tail, widths = _tail(f)
    extents = np.vstack([body, tail-widths[:, None], tail+widths[:, None]])
    if f < 47:
        # 斜投影的两条切边，慢慢抽窄到碗足的一点。
        root = np.column_stack((121*np.cos(theta), 36*np.sin(theta)))
        size = 1-_ease(f, 30, 47)
        hull = np.vstack([root*size+(360, 844), (body-(x, y))*size+(x, y)])
        extents = np.vstack([extents, hull])
    origin = np.maximum(0, np.floor(extents.min(0)).astype(int)-28)
    x0, y0 = origin
    x1, y1 = np.ceil(extents.max(0)).astype(int)+28
    roi = im[y0:y1, x0:x1]
    mask = np.zeros(roi.shape[:2], 'uint8')
    if f < 47:
        cast = cv2.convexHull(np.rint((hull-origin)*16).astype('i'))
        cv2.fillConvexPoly(mask, cast, 255, cv2.LINE_AA, 4)
    _stroke(mask, tail-origin, widths, 255)
    cv2.fillPoly(mask, [np.rint((body-origin)*16).astype('i')], 255, cv2.LINE_AA, 4)
    # 让影子带着木纹，飞起来才吃实墨；一冷一暖两道逆光。
    lift = _ease(f, 145, 154)*(1-_ease(f, 176, 183))
    ink = cv2.GaussianBlur(mask, (0, 0), 4.5-3.6*awake)
    alpha = cv2.convertScaleAbs(ink, alpha=.83+.11*awake+.06*lift)
    _tint(roi, alpha, (31, 16, 22))
    if awake > 0:
        shade = cv2.GaussianBlur(mask, (0, 0), 7)
        _glow(roi, cv2.subtract(ink, np.roll(shade, (10, 9), (0, 1))), (29, 17, 15))
        for d, color in ((4, (84, 66, 58)), (-3, (22, 70, 133))):
            edge = cv2.subtract(ink, np.roll(ink, (3, d), (0, 1)))
            _glow(roi, edge, [c*awake for c in color])
    if 30 <= f < 176:
        _face(im, f)


def _cel(source, light):
    # 直通 alpha 先变成预乘，避免小青花边缘采样到透明处的底色。
    a = source[:, :, 3:]
    rgb = source[:, :, :3] * (a.astype('f')/255) * np.array(light, 'f')
    return np.dstack((np.minimum(255, rgb+.5).astype('uint8'), a))


def _over(dst, cel, x, y):
    cut = dst[y:y+cel.shape[0], x:x+cel.shape[1]]
    inv = cv2.cvtColor(255-cel[:, :, 3], cv2.COLOR_GRAY2BGR)
    cv2.multiply(cut, inv, dst=cut, scale=1/255)
    cv2.add(cut, cel[:, :, :3], dst=cut)


def _foot(foot, f, lift):
    shade = np.zeros((170, 360), 'uint8')
    returned = _ease(f, 179, 188)
    cv2.ellipse(shade, (197, 79), (114, 41), 0, 0, 360, round(59+returned*123), -1)
    shade = cv2.GaussianBlur(shade, (0, 0), 9)
    cv2.ellipse(shade, (180, 77), (73, 17), 0, 0, 360, 235, -1)
    shade = cv2.GaussianBlur(shade, (0, 0), 3+lift*.10)
    _tint(foot, cv2.resize(cv2.convertScaleAbs(shade, alpha=1-.007*lift), (720, 340)),
          (30, 15, 21))
    # 空碗的反光在落桌前先从底下一掠而过。
    flare = _pulse(f, 183, 192, 197)
    if flare:
        _glow(foot, cv2.resize(shade, (720, 340)), (36*flare, 94*flare, 201*flare))


def _develop(empty, full, radius, f):
    if f <= 182:
        return empty
    if f >= 210:
        return full
    if f <= 194:
        # 碗底生热，瓷釉映出霞斑。
        r = _ease(f, 182, 194)
        ring = np.exp(-radius**2/(.02+.23*r))*r
        cel = empty.copy()
    else:
        # 刚落下先撞出一圈光，沿口并非圆形遮罩：一圈雾笔带过，留在外面的青花最后回暖。
        d = radius-((f-194)*.125+.025*max(0, f-201)**2)
        mix = np.clip(.5-4*d, 0., 1.)[:, :, None]
        cel = (mix*full+(1-mix)*empty+.5).astype('uint8')
        ring = np.exp(-44*d*d) * (1-_ease(f, 201, 206))
    light = np.minimum(255, cel[:, :, 3]*ring)[:, :, None]
    cel[:, :, :3] = np.minimum(255, cel[:, :, :3]+light*np.array([.39, .71, .95], 'f'))
    return cel


def _heat(im, f):
    if f <= 200:
        return
    p = np.linspace(0, 1, 64)
    canvas = np.zeros((195, 220), 'uint8')
    for i, (start, rise) in enumerate(((72, 127), (107, 160), (149, 103))):
        age = (f-200-i*2.3)*.082
        if age <= 0:
            continue
        q = p*min(1, age/2.8)
        x = start + q*(14*np.sin(q*7-age+i*2) + 10*np.sin(q*11-age*1.6+i) - 16)
        y = 174-rise*q
        width = (.8+8*p)*np.sin(np.pi*p)**.71*(1+.55*np.sin(q*12-age+2*i))
        _stroke(canvas, np.column_stack((x, y)), width, round(182*_ease(age, 0, 1.8)))
    sharp = cv2.GaussianBlur(canvas, (0, 0), 2.1)
    haze = cv2.GaussianBlur(canvas, (0, 0), 9)
    _glow(im[380:770, 140:580], cv2.resize(cv2.addWeighted(sharp, .5, haze, .7, 0),
                                          (440, 390)), (53, 67, 72))


def build(table, empty, full):
    """接收 BGR 桌面和两张 BGRA 瓷碗，返回可乱序取帧的镜头。"""
    dusk_room, lit_room = _room(table)
    dusk = cv2.resize(_cel(empty, (.89, .81, .76)), (576, 414))
    dinner = cv2.resize(_cel(full, (1, 1, 1)), (576, 414))
    v, u = np.ogrid[:414, :576]
    # 实拍碗口纵半轴约 85px，菜堆冒出后沿约 26px，前沿的光先抵瓷边。
    radius = np.hypot((u-288)/248, (v-205)/np.where(v < 205, 100, 73))
    radius += .021*np.sin(.04*u+.064*v)+.008*np.sin(.18*u-.041*v)
    radius = radius.astype('f')

    def frame(t):
        f = round(t*30)
        drop = round(48*_ease(f, 181, 216))
        # F182 撞底，F195 瓷足落桌。重心沿抛物线，侧倾余振迅速消失。
        lift = max(0., 72*(f-182)*(195-f)/42.25, 8*(f-195)*(200-f)/6.25)
        rock = -4*_pulse(f, 182, 186, 191) + 1.9*_pulse(f, 191, 194, 196)
        rock -= .8*_pulse(f, 196, 198, 202)
        y = round(515 + drop - lift)
        warm = _ease(f, 187, 208)
        if 0 < warm < 1:
            room = cv2.addWeighted(dusk_room, 1-warm, lit_room, warm, 0)
        else:
            room = lit_room if warm else dusk_room
        im = room[48-drop:1328-drop].copy()
        _glint(im, f)
        _project(im, f)
        _foot(im[720+drop:1060+drop], f, lift)
        # 上升擦前沿、落下绕后沿；凌空时换遮挡顺序，避免贴着青花跳层。
        if f < 146 or 169 <= f < 185:
            _ink(im, f)
        bowl = _develop(dusk, dinner, radius, f)
        if rock:
            mat = cv2.getRotationMatrix2D((288, 205), rock, 1)
            bowl = cv2.warpAffine(bowl, mat, (576, 414))
        _over(im, bowl, 72, y)
        if 146 <= f < 169:
            _ink(im, f)
        _heat(im, f)
        blink = max(_pulse(f, 18, 21, 24), .57*_pulse(f, 24, 25, 28))
        if blink:
            fade = np.clip((np.arange(1280)-455)/116, 0, 1)
            gains = 1 - blink*fade[:, None]*[.26, .47, .61]
            im[:] = im*gains[:, None].astype('f')
        return im

    return frame


def foley(m):
    """只取器物、摩擦与气流。让影子先软落、真碗最后清脆地响一声。"""
    from foley import BODY, KNOCK, RUB, SLIP, TIP

    m.air(0, 9, -39, (95, 540), -.29, peak=.45, flutter=2)
    m.cut(TIP, 21/30, -23, .71, .16)
    m.cut(SLIP, 51/30, -19, .66, (.45, .19))
    m.cut(BODY, 60/30, -18, .58, .13)
    # 探鼻两下，第二下更短、更急。
    m.air(2.15, .19, -25, (590, 3300), .04, .67, 26)
    m.air(2.47, .15, -23, (850, 3900), -.06, .66, 34)
    m.air(2.94, .57, -18, (250, 1500), (.16, -.59), .39)
    m.cut(BODY, 106/30, -14, .41, -.56)
    # 扑空后空出一拍。掠向左上时风变轻，俯冲沿右声道回到碗底。
    m.cut(RUB, 143/30, -23, .78, -.56)
    m.air(4.8, .61, -16, (225, 2100), (-.69, -.12), .33)
    m.air(5.49, .67, -15, (107, 1700), (.68, .07), .76)
    m.cut(KNOCK, 182/30, -15, .58, .1)
    m.cut(BODY, 195/30, -12, .49)
    m.china(195/30, -8, size=1.21, ring=.22)
    m.air(6.56, 1.14, -26, (420, 4300), .03, .26, 14)
