"""风满画屏。把 C 的绢面沿金边展开，再按灰模的下摆弧线和褶浪逆映射。"""
from math import pi, sin

import cv2
import numpy as np

import lens
from lens import step
from veil import HEM


# 灰模的近景轮廓，第一列为影片帧号；中点高度、左右落差、弯度均按画高。
# 扣住 F201..213 的四角，之后只收不放，右端最后出画。
EDGE = (
    (158, .55, .01, .0), (170, .615, .05, .008), (180, .656, .16, .024),
    (186, .715, .26, .039), (190, .770, .31, .043), (194, .852, .37, .044),
    (196, .897, .42, .045), (198, .969, .36, .037), (201, 1.109, .16, .015),
    (205, 1.205, .13, .011), (209, 1.171, .13, .008), (213, 1.079, .13, .005),
    (216, 1.030, .18, .003), (220, .856, .31, .002), (225, .579, .37, .012),
    (228, .476, .43, .013), (232, .260, .48, .008), (235, .050, .52, -.013),
    (238, -.343, .57, -.023),
)

# C 原画上实测的绢面边界（坐标折合 540×960）。贴着金线外的亮边向内收几像素，
# 右上绕开窗框，左上绕开竹叶。不把窗格、石台、鸟或下层帘子烙进前幅。
HEM_X = (0, 44, 84, 124, 164, 204, 244, 284, 324, 364, 404, 444, 484, 524, 540)
HEM_Y = (584, 592, 611, 641, 679, 715, 746, 772, 796, 819, 840, 855, 869, 879, 881)


def _ramp(u):
    s = np.clip(u, 0, 1)
    return s*s*(3-2*s)


def _sample(c, u, r):
    """u 沿纬向，r 自由边为 0，往帘头为 1。细节只在原画上采样一次。"""
    x = 3 + u*(533-78*_ramp(r/.46))
    hem = np.interp(x, HEM_X, HEM_Y).astype('f') - 5
    top = 167 + 51*_ramp((152-x)/95)
    y = hem + (top-hem)*r
    mx = cv2.resize(x*(c.shape[1]/540), (lens.W, lens.H), interpolation=cv2.INTER_CUBIC)
    my = cv2.resize(y*(c.shape[0]/960), (lens.W, lens.H), interpolation=cv2.INTER_CUBIC)
    return cv2.remap(c, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)


def build(art):
    cv2.setNumThreads(1)
    c = art[2]
    # 低分辨率只用于算连续坐标场，渲染和描边都取全幅原纹理。
    x = (np.arange(lens.W//4, dtype='f')[None, :]+.5)/(lens.W//4)
    y = (np.arange(lens.H//4, dtype='f')[:, None]+.5)/(lens.H//4)

    def lining(im, t):
        # 衬纱在窗后，侧移视差和迎风的前幅不同。取一层无金边的平纹。
        center = (0, 11, 20)
        cx, cy = lens.project(t, center)
        width = lens.width_at(t, center)
        wind = step(t, 4.65, 5.79)
        u = .72 + (x-cx)*width/183 + .036*np.sin(6*y-3*t)*wind
        r = .51 + (cy-y)*width/156 + .037*np.cos(13*u+4*y-4*t)*wind
        cloth = _sample(c, u, r)
        cv2.convertScaleAbs(cloth, dst=im, alpha=.78+.13*wind, beta=7)

    def billow(im, t, outside):
        f = t*lens.FPS
        wind = step(t, 4.65, 5.9)
        rush = step(f, 187, 207)
        draw = step(f, 211, 238)
        depth, = lens.dolly(t, HEM)
        center = lens.project(t, (0, depth, 16))[0]
        mid, slope, bend = lens.dolly(f, EDGE)
        hem = mid + slope*(x-.5) + bend*np.sin(2*pi*(x-.5))
        if f < 170:
            # 开窗前，按摄影表投影窗后的下摆；闭合花格后仍看得到风先来。
            left, right = (lens.project(t, (a, depth, 2.3)) for a in (-30, 30))
            base = left[1]+(x-left[0])*(right[1]-left[1])/(right[0]-left[0])
            hem = base+(hem-base)*step(f, 158, 170)

        phase = (t-4.65)*wind
        crown = .17 - .033*np.cos(6.8*x-1.8+sin(2.1*phase)) - .82*rush
        crown -= .11*_ramp((x-.66)/.34)
        crown -= .16*(1-wind)
        height = (hem-crown)*(1-rush) + 1.62*rush
        r = np.clip((hem-y)/height, 0, 1)
        # 褶浪沿绢面斜行；近景时放大到局部而非冻结整幅布。
        wave = 7*r + 3.3*x - 4.9*phase
        warp = wind*r*(1-r)
        zoom = .58 + .34*wind - .50*rush
        u = .5 + zoom*(x-.5) - .48*(center-.5)*(1-rush)
        u = u + .127*rush - .31*draw + .08*warp*np.sin(wave)
        r += .08*warp*np.cos(1.38*wave+.55*np.sin(7*x))
        cloth = _sample(c, np.clip(u, 0, 1), r)
        shade = .81+.18*wind+.049*wind*np.sin(wave+.38*np.sin(12*r))
        # 逆光透过的帘口比帘腹薄，边沿只留一线亮绢。
        shade += .12*wind*np.exp(-130*np.minimum(r, 1-r))
        light = cv2.resize(shade, (lens.W, lens.H))
        cloth = cv2.multiply(cloth, cv2.merge([light]*3), dtype=cv2.CV_8U)

        # 同一扇绢先在窗内画，鼓出窗口的部分才叠到花格和角色前。
        distance = np.minimum(hem-y, y-crown)*lens.H
        if outside and f < 189:
            # 自由边先被吹到窗台前，帘头仍在扇内。按布料经向展开，
            # 不再让同一条竖直遮罩在下摆右侧切出直角。
            radius = .72*_ramp((f-165)/(14+10*_ramp(r/.28)))
            edge = radius*(1-.27*r*r) - np.abs(x-center)
            distance = np.minimum(distance, edge*lens.W)
        alpha = cv2.resize(distance, (lens.W, lens.H), interpolation=cv2.INTER_CUBIC)
        alpha = np.clip(.5 + alpha/(2+4*rush), 0, 1)
        cv2.blendLinear(cloth, im, alpha, 1-alpha, dst=im)

    def inside(im, t):
        if t*lens.FPS < 201:
            lining(im, t)
            if t*lens.FPS < 189:
                billow(im, t, False)

    def front(im, t):
        if 165 < t*lens.FPS < 238:
            billow(im, t, True)

    return inside, front
