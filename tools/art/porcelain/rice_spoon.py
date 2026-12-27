"""青花玲珑瓷匙母型。厘米，Z 朝上，Y 从匙尖指向柄尾，匙心在原点上方。"""
import numpy as np


# 纵向控制环：Y、半宽、腹底、内底、唇高。按标尺图确定 13 × 4.5 cm，
# 另以实物正反面与侧影拟合匙腹、收肩和弯颈；各角度参照见同目录 README。
_SECTIONS = (
    (-3.160, .000, 1.640, 1.640, 1.640),
    (-3.151, .164, 1.566, 1.711, 1.711),
    (-3.105, .420, 1.470, 1.775, 1.782),
    (-2.975, .781, 1.280, 1.713, 1.790),
    (-2.700, 1.18, 1.005, 1.408, 1.775),
    (-2.320, 1.55, .632, .997, 1.753),
    (-1.860, 1.85, .241, .603, 1.732),
    (-1.450, 2.03, .000, .414, 1.721),
    (-.980, 2.17, .000, .361, 1.719),
    (-.490, 2.26, .000, .343, 1.728),
    ( .000, 2.30, .000, .338, 1.742),
    ( .490, 2.27, .000, .343, 1.756),
    (1.080, 2.17, .000, .351, 1.773),
    (1.720, 1.97, .000, .363, 1.788),
    (2.330, 1.69, .000, .395, 1.803),
    (2.830, 1.42, .000, .438, 1.833),
    (3.350, 1.18, .237, .671, 1.906),
    (3.940, .974, .610, 1.035, 2.056),
    (4.610, .845, 1.098, 1.534, 2.286),
    (5.320, .775, 1.613, 2.031, 2.580),
    (6.100, .743, 2.091, 2.483, 2.902),
    (6.930, .750, 2.503, 2.875, 3.210),
    (7.840, .776, 2.877, 3.235, 3.501),
    (8.750, .798, 3.174, 3.523, 3.751),
    (9.300, .795, 3.325, 3.666, 3.865),
    (9.590, .749, 3.405, 3.751, 3.887),
    (9.760, .611, 3.473, 3.811, 3.876),
    (9.824, .352, 3.566, 3.794, 3.797),
    (9.840, .000, 3.682, 3.682, 3.682),
)


def _ring(y, radius, base, well, lip):
    """从腹底沿左侧翻过圆唇进入槽底，再镜像回到右侧。一圈 24 个控制点。"""
    outer, inner = lip-base, lip-well
    # 平底渐变为柄背的圆脊。以厘米而非截面比例控制唇口，窄颈也有瓷胎厚度。
    lift = np.clip((y-2.83)/1.78, 0., 1.)
    # 匙肚前后两端的腹壁向中线收圆，内胆随胎体抬起，留下椭圆足迹。
    roll = np.interp(y, [-2.97, -2.32, -1.86, -1.45, -.98, -.49, 1.08, 1.72, 2.83, 3.94],
                     [0, .16, .255, .215, .079, 0, 0, .046, .145, 0])
    x = [0, .32*radius, .57*radius, .745*radius, .886*radius, radius+.025,
         radius-.065, radius-.175, min(.81*radius, radius-.212),
         .65*radius, .49*radius, .26*radius, 0]
    z = [base, base+.022*lift, base+.080*lift+roll*.57, base+.084*outer+.11*lift+roll,
         base+.39*outer+.055*lift+.62*roll, lip-.158, lip+.043, lip-.009,
         well+.71*inner+.31*roll, well+.295*inner+.56*roll,
         well+.055*inner+.31*roll, well+.004*inner, well]
    # 到端点前唇峰沿圆角向中线合拢，最后才收成椭圆；直接缩放侧壁会压出豁口。
    gap = min(y-_SECTIONS[0][0], _SECTIONS[-1][0]-y)
    if gap < .20:
        a = np.linspace(0., np.pi, 13)
        x = radius*np.sin(a)
        if gap < .03:
            z = base+.5*outer*(1-np.cos(a))
        else:
            bend = np.clip((gap-.04)/.14, 0., 1.)
            edge = [0, .015, .06, .126, .251, .425, .63+.095*bend,
                    .832+.17*bend, .996+.04*bend, 1.016]
            z = np.r_[base+outer*np.array(edge), well+inner*np.array([.62, .16, 0.])]
    x = np.asarray(x)
    half = np.stack((-x, np.full_like(x, y), z), axis=1)
    return np.concatenate([half, half[-2:0:-1]*[-1, 1, 1]])


def _spline(points, steps):
    """沿第一维取均匀三次 B 样条，两端各含一个辅助控制环。"""
    t = np.arange(steps)/steps
    weights = np.stack(((1-t)**3, 4-6*t*t+3*t**3, 1+3*t+3*t*t-3*t**3, t**3), 1)/6
    knots = np.lib.stride_tricks.sliding_window_view(points, 4, axis=0)
    samples = np.einsum('si,nwci->nswc', weights, knots).reshape(-1, *points.shape[1:])
    end = (points[-3]+4*points[-2]+points[-1])/6
    return np.concatenate([samples, end[None]])


def surface(dense=False):
    """返回 [纵向, 闭环, XYZ]，面绕序为列在先、行在后，首尾各收一极点。

    周向 0/1 是腹底，1/4 左唇、1/2 槽底、3/4 右唇。高模每四点与低模重合。
    """
    steps = 8 if dense else 2
    net = np.array([_ring(*row) for row in _SECTIONS])
    # 纵向端点绕极点镜像，令 Y 在极点处切线为零。横向周期延拓，焊缝在腹底。
    for end, neighbor in ((0, 1), (-1, -2)):
        net[end, :, 1] += (net[end, :, 1]-net[neighbor, :, 1])*.5
    before = 2*net[0]-net[1]
    after = 2*net[-1]-net[-2]
    before[:, 1], after[:, 1] = net[1, :, 1], net[-2, :, 1]
    rings = _spline(np.concatenate(([before], net, [after])), steps)
    hoop = np.concatenate((rings[:, -1:], rings, rings[:, :2]), axis=1)
    p = _spline(hoop.swapaxes(0, 1), steps).swapaxes(0, 1)
    p[:, -1] = p[:, 0]
    p[[0, -1]] = p[[0, -1], :1]
    stride = steps//2
    p[..., 0] *= 4.5/np.ptp(p[::stride, ::stride, 0])
    return p


def border(u, v, inside, grain):
    """在俯视轮廓上找每个釉点的垂足；横向留白包边，沿弧长排连续菱花。

    u = X*.08、v = -Y*.08（X/Y 为母型厘米坐标），inside 为内壁布尔遮罩，
    grain 为同形状噪声或全零数组；返回同形状的青花笔触浓度。
    """
    def band(a, center, radius, soft):
        return np.clip((radius-abs(a-center))/soft+.5, 0, 1)

    p = surface()
    rim = np.stack((p[..., 0].max(1), p[:, 0, 1]), axis=1)*[.08, -.08]
    x, y = abs(u[inside]), v[inside]
    distance = np.full_like(x, np.inf)
    route = np.zeros_like(x)
    length = 0.
    for (x0, y0), (dx, dy) in zip(rim, np.diff(rim, axis=0)):
        step = np.hypot(dx, dy)
        t = np.clip(((x-x0)*dx+(y-y0)*dy)/(step*step), 0., 1.)
        d2 = (x-x0-t*dx)**2+(y-y0-t*dy)**2
        route = np.where(d2 < distance, length+t*step, route)
        distance = np.minimum(distance, d2)
        length += step
    width = .031+.016*band(y, .02, .24, .29)
    t = (np.sqrt(distance)-.013+grain[inside]*.00032)/width
    diamond = abs(t-.5)*2+abs(np.sin(22*np.pi*route/length))
    dye = np.zeros_like(u)
    dye[inside] = (.93*band(t, 0., .095, .08)+.76*band(t, 1., .055, .09)
                   +.76*band(diamond, .92, .18, .15)+.86*band(diamond, 0., .32, .18))
    return dye
