"""《早雀打滑》V26.4。按灰模的关节、落点和摄影深度重新铺 V25 原画。"""
from math import atan2, cos, degrees, radians, sin

import cv2
import numpy as np

import lens
from lens import pulse, step
import tumble


def _xy(t, point):
    return np.array(lens.project(t, point)) * (lens.W, lens.H)


def _turn(deg):
    a = radians(deg)
    return np.array(((cos(a), -sin(a)), (sin(a), cos(a))))


def _direction(d):
    return degrees(atan2(d[1], d[0]))


# 描边坐标按 540×960 取景稿标记，纹理始终从未缩小的 941×1672 画稿采样。
class _Cut:
    def __init__(self, image, pivot, points, soft=.8, warm=0, plume=False):
        self.density = image.shape[0]/960
        contour = np.rint(np.asarray(points).reshape(-1,2)*self.density).astype(np.int32)
        x,y = np.maximum(0, contour.min(axis=0)-10)
        w,h = contour.max(axis=0)+11
        patch = image[y:h,x:w]
        alpha = np.zeros(patch.shape[:2],np.uint8)
        cv2.fillPoly(alpha, [contour-(int(x),int(y))], 255, lineType=cv2.LINE_AA)
        alpha = cv2.GaussianBlur(alpha,(0,0),soft*self.density)
        if plume:
            # B 的白墙从长飞羽的缝里透出来。只对这两片使用冷暖差细分羽缘。
            red = patch[:,:,2].astype(np.float32)-patch[:,:,0]
            alpha = alpha*np.clip((red-10)/17,0,1)
        self.center = np.asarray(pivot)*self.density - (x,y)
        self.data = np.dstack((patch, alpha))
        if warm:
            # 只在趾尖向光的外轮廓补薄薄一线暖光，保留内部原画指节暗面。
            rim = cv2.subtract(alpha,cv2.erode(alpha,np.ones((5,5),np.uint8)))
            light = warm * rim[...,None]/255
            patch = np.minimum(255,patch + light*(48,119,142))
        self.data[:,:,:3] = patch * (alpha[...,None]/255)

    def blink(self, center, radius, amount):
        if amount < .02:
            return self.data
        # 眼球两边的羽毛向中间合拢，保留一线深色眼睑。
        x,y = self.center + np.asarray(center)*self.density
        r = radius*self.density
        crop = self.data.copy()
        l = max(0,int(x-1.65*r))
        u = max(0,int(y-1.55*r))
        patch = crop[u:int(y+1.55*r),l:int(x+1.65*r)]
        j,i = np.indices(patch.shape[:2],np.float32)
        h = (j-y+u)/r
        d = ((i-x+l)/r)**2 + h*h
        v = np.tanh(12*h)*amount*r*np.clip(.83-.56*np.sqrt(d),0,1)
        lid = cv2.remap(patch,i,(j+v).astype(np.float32),cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE)
        # 倒挂时眼眶贴着面颊轮廓；眼睑动作不能拉进透明边。
        np.copyto(patch,lid,where=lid[:,:,3:]>=patch[:,:,3:])
        return crop

    def transform(self, anchor, scale, angle, stretch):
        m = _turn(angle)*(np.asarray(stretch)*scale/self.density)
        move = anchor - m @ self.center
        return m, move

    def draw(self, im, anchor, scale, angle=0, stretch=(1,1), opacity=1., blink=None):
        if opacity <= 0:
            return
        m, move = self.transform(anchor, scale, angle, stretch)
        h,w = self.data.shape[:2]
        corners = np.array(((0,0),(0,h),(w,h),(w,0))) @ m.T + move
        x,y = np.maximum(0,np.floor(corners.min(axis=0)).astype(int)-1)
        r,b = np.minimum(im.shape[1::-1],np.ceil(corners.max(axis=0)).astype(int)+1)
        if r<=x or b<=y:
            return
        affine = np.column_stack((m,move-(x,y)))
        src = self.blink(*blink) if blink else self.data
        layer = cv2.warpAffine(src, affine, (int(r-x),int(b-y)))
        dst = im[y:b,x:r]
        # 预乘 alpha 在变形前完成，透明边上不混入原底色或黑边。
        a = layer[:,:,3:].astype(np.float32)*(opacity/255)
        dst[:] = np.minimum(255, dst*(1-a) + layer[:,:,:3]*np.float32(opacity) + .5)


def _shadow(im, pt, rx, ry, strength):
    if strength <= 0:
        return
    x,y = pt
    l,r = max(0,int(x-2*rx)),min(im.shape[1],int(x+2*rx+1))
    u,b = max(0,int(y-2*ry)),min(im.shape[0],int(y+2*ry+1))
    if b<=u or r<=l:
        return
    j,i = np.ogrid[u:b,l:r]
    shade = np.exp(-1.5*(((i-x)/rx)**2 + ((j-y)/ry)**2))
    im[u:b,l:r] = im[u:b,l:r]*(1-strength*shade[...,None])+.5


def _hook(b):
    return _Cut(b, (267,286), [
        246,301, 244,292, 247,285, 251,282, 255,274, 261,271, 265,268,
        269,269, 276,265, 282,266, 287,269, 291,267, 297,271, 299,275,
        294,274, 289,274, 284,278, 277,278, 273,282, 269,289, 267,296,
        265,303, 272,300, 278,294, 281,294, 277,303, 270,309, 262,310,
        260,317, 254,316, 254,309, 250,309], .58, warm=.93)


def _upright(a):
    # A 以腹部为重心，额冠、下喙与收翅各有支点。领口多留一截作扭头的搭接。
    parts = dict(
        chest = _Cut(a,(225,559),[
            121,617, 123,542, 139,509, 164,480, 191,462, 232,453, 292,462,
            327,478, 340,500, 339,517, 345,528, 344,548, 340,566,
            329,588, 312,614, 290,634, 264,653, 230,667, 203,673, 173,675,
            155,672, 145,664, 130,659],1.9),
        head = _Cut(a,(286,451),[
            167,475, 169,453, 188,415, 206,394, 228,379, 251,367,
            272,363, 295,363, 314,367, 330,375, 341,384, 354,398,
            367,397, 386,393, 403,392, 387,401, 371,418, 366,430,
            370,440, 367,453, 360,472, 346,493, 337,513, 318,524,
            298,535, 272,531, 245,512, 206,499, 190,497, 175,489],1.1),
        jaw = _Cut(a,(366,433),[
            359,427, 369,431, 388,429, 404,425, 391,436, 377,442, 367,449, 360,443],.5),
        crest = _Cut(a,(233,382),[
            217,385, 210,369, 201,359, 188,354, 173,354, 160,360, 168,355,
            181,350, 194,351, 210,359, 205,348, 205,339, 213,326, 224,319,
            240,316, 224,322, 215,332, 212,343, 216,356, 226,371, 244,382],.65),
        wing = _Cut(a,(222,532),[
            92,537, 115,519, 148,493, 183,481, 212,485, 242,494,
            259,509, 268,524, 264,547, 248,566, 224,580, 199,590,
            186,603, 161,610, 134,622, 94,641, 77,642, 87,631,
            62,639, 60,634, 69,617, 55,621, 56,615, 73,583, 66,588, 73,562],1.25),
        tail = _Cut(a,(148,607),[
            15,651, 35,633, 58,608, 122,569, 165,580, 168,616, 113,648, 86,666,
            62,685, 53,683, 48,689, 39,687, 47,670, 31,676, 25,670,
            33,659, 18,659],1.15),
        leg = _Cut(a,(143,711),[
            134,715, 140,706, 148,679, 158,661, 169,658, 165,671,
            158,681, 149,709, 154,715],.68),
        foot = _Cut(a,(145,720),[
            111,722, 114,713, 126,707, 135,709, 143,705, 152,710, 166,715,
            178,715, 184,719, 185,725, 177,721, 168,723, 170,729,
            164,725, 155,725, 144,721, 130,717, 122,721, 121,717, 115,718],.6))
    # 喙抵住深色花棂时，保留喙尖的逆光，压低下缘明度。
    bill = parts['head']
    j,i = np.indices(bill.data.shape[:2])
    x,y = (i-bill.center[0])/bill.density+286,(j-bill.center[1])/bill.density+451
    dark = np.clip((x-365)/13,0,1)*np.clip((y-392)/4,0,1)*np.clip((431-y)/9,0,1)
    bill.data[:,:,:3] = bill.data[:,:,:3]*(1-.32*dark[...,None])
    return parts


def _inverted(b):
    return dict(
        chest = _Cut(b,(220,476),[
            103,477, 117,455, 138,436, 147,413, 181,394, 207,385, 240,372,
            258,381, 282,397, 300,416, 318,443, 326,478, 333,514, 322,549,
            304,567, 286,583, 243,596, 203,584, 158,552, 140,531, 125,505],1.55),
        head = _Cut(b,(255,618),[
            166,552, 193,534, 223,525, 240,533, 264,541, 286,537, 312,550,
            333,571, 348,600, 354,626, 350,650, 359,663, 369,681,
            350,671, 334,668, 325,678, 305,691, 280,701, 248,704, 223,699,
            201,687, 180,668, 170,646, 166,608],1.0),
        jaw = _Cut(b,(332,670),[
            318,659, 331,665, 341,672, 349,695, 354,702, 339,694, 326,684, 320,675],.5),
        crest = _Cut(b,(253,700),[
            234,697, 252,695, 276,692, 260,711, 252,728, 250,746,
            256,762, 268,772, 256,766, 248,757, 245,744, 247,723,
            253,711, 229,728, 219,744, 219,756, 225,766, 215,758, 214,747,
            220,733, 232,718, 244,709],.6),
        left = _Cut(b,(190,566),[
            96,559, 112,546, 140,541, 168,536, 198,548, 213,569, 219,603,
            207,630, 188,658, 172,676, 156,683, 149,700, 121,725, 96,747, 76,754,
            66,766, 54,773, 49,768, 55,753, 71,729, 44,750, 32,756, 27,753, 35,737,
            63,702, 41,716, 22,728, 25,714, 45,686, 74,657, 62,658, 69,647,
            93,624, 75,627, 83,614, 107,594, 96,591, 100,583, 117,567, 100,569],1.15,plume=True),
        right = _Cut(b,(326,529),[
            318,558, 320,497, 329,462, 341,435, 352,420, 354,444, 367,410,
            382,393, 379,418, 398,387, 414,373, 425,374, 422,393,
            411,418, 443,383, 463,365, 477,364, 483,372, 479,389, 462,424,
            490,401, 512,386, 519,390, 514,409, 493,454, 475,472, 513,463,
            528,463, 525,476, 497,510, 518,494, 524,494, 516,508, 499,538,
            479,543, 449,550, 443,559, 425,561, 412,566, 389,569, 367,577,
            348,593, 328,576],1.05,plume=True),
        tail = _Cut(b,(166,421),[
            58,380, 65,376, 90,381, 77,369, 71,356, 77,350, 91,355, 95,343,
            103,342, 110,329, 120,329, 132,339, 155,368, 181,398, 189,423,
            152,449, 114,426, 81,404, 61,389],.94),
        hook = _hook(b),
        shank = _Cut(b,(258,309),[
            253,305, 264,305, 260,337, 263,361, 266,379, 253,397, 224,395,
            218,379, 233,368, 241,353, 248,340],1.03),
        foot = _Cut(b,(98,502),[
            129,480, 118,494, 104,501, 110,513, 116,526, 110,533, 108,524,
            101,516, 96,522, 89,541, 90,549, 82,550, 83,536, 88,523,
            77,533, 68,544, 69,551, 63,546, 68,533, 85,514, 65,516,
            57,525, 55,518, 60,512, 81,504, 79,494, 73,494, 77,488,
            89,494, 96,494, 114,477],.77))


def _toes(c):
    return _Cut(c,(100,834),[
        84,835, 88,830, 94,830, 98,826, 102,825, 107,827,
        112,828, 118,833, 117,839, 111,834, 103,833, 103,840,
        98,835, 93,832],.43,warm=.66)


def _plant(im, part, foot, hip, s, tilt):
    # 让同一根胫骨从脚踝伸向腹内，不透出台面。
    ankle = foot+_turn(tilt) @ (np.array((-2,-9))*s)
    d = hip-ankle
    part['leg'].draw(im,ankle,s,_direction(d)+72,(1,np.linalg.norm(d)/(51*s)))
    part['foot'].draw(im,foot,s,tilt)


def _look(im, part, head, scale, angle, blink, gape, flick):
    basis = _turn(angle)*scale
    part['head'].draw(im,head,scale,angle,blink=((39,-30),20,blink))
    part['crest'].draw(im,head+basis@(-53,-69),scale,angle+flick)
    part['jaw'].draw(im,head+basis@(80,-18),scale,angle-39*(1-gape))


def _perch(im, p, t, body, s, axis, a, b, shade):
    tap = sum(pulse(t,h-.132,h,h+.12) for h in (52/30,62/30))
    recoil = sum(pulse(t,h,h+.12,h+.21) for h in (52/30,62/30))
    lean = (axis+60)*(.55+.45*step(t,2.78,3.13))
    basal = _turn(lean)*s
    weight = step(t,.6,.8)-step(t,2.74,2.94)
    lift = np.clip(p.feet[0][2]/5,0,1)
    floor = _xy(t,(*p.body[:2],0))
    shade(im,floor+(17*s,0),148*s,22*s,.29*weight*(1-lift))
    jump = step(t,2.61,2.97)
    for i in (1,0):
        contact = _xy(t,p.feet[i])
        shadow = weight*(1-lift)*(1-step(t,2.83,2.94) if not i else 1)
        shade(im,contact+(5,3),39*s,6*s,.6*shadow)
        hip = body + basal @ (12-22*i,76*p.squash)
        if i==0 or t<3.02:
            _plant(im,a,contact,hip,s,-6*jump+(15 if not i else 0)*jump)
    drag = step(t,88/30,93/30)
    left = body + _turn(lean*(1-drag)-24*drag) @ (-77,48)*s
    a['tail'].draw(im,left,s,(lean+6*sin(10*t)+10*p.beat)*(1-drag)-26*drag)
    aft = body + basal @ (-18,-49)
    spread = p.wing*(1-step(t,2.71,2.88))
    if spread>0:
        b['right'].draw(im,aft,s,lean+28*p.beat,
                        (-.86*spread,.95*spread))
    # A 原稿肩后还画有折翼的内半幅；同一扇翼翻起时从翼下露出 B 的绒腹。
    if t < 89/30:
        a['chest'].draw(im,body,s,lean,(1.01,p.squash))
    else:
        b['chest'].draw(im,body,s,axis-76)

    cock = pulse(t,1.09,1.47,1.62)
    turn = step(t,2.82,3.14)
    angle = (10-16*cock+21*tap-10*recoil + .59*lean
             -12*step(t,2.66,2.89)+14*turn)
    # 先轻缩颈，喙尖落点则严格钉在窗框上。
    head = body+basal@(39+24*turn-9*recoil,-100*p.squash-6*cock)
    size = s*(.94+.04*cock)
    tip = _xy(t,p.beak)
    head += tap*(tip-head-_turn(angle)@(np.array((117,-59))*size))
    _look(im,a,head,size,angle,p.blink,p.gape,5*p.beat+7*recoil-5*cock)
    shoulder = body + basal @ (-3,-27)
    fold = 1-step(t,84/30,88/30)
    if fold>0:
        a['wing'].draw(im,shoulder,s,lean+21*spread,(fold-.18*spread,.96*fold))
    if spread>0:
        b['left'].draw(im,shoulder,s,lean*.42+spread*(80+42*p.beat)-62*turn,
                       (.89*spread,.98*spread))


def _wings(im,p,t,body,s,tilt,b,near):
    # 翻身时近翼先越过眉眼，远翼才在另一侧完全张开。
    open_ = step(t,2.79,3.10)
    if open_<=0:
        return
    if near:
        shoulder = body + _turn(tilt) @ (np.array((-30,90))*s)
        angle = tilt*.46 + 5 - 26*p.beat + 4*sin(t*17)
        scale = s*open_
        stretch = (1-.14*abs(p.beat),.98+.08*p.beat)
        if t<99/30:
            # 近翼从 A 肩根展开，扫向镜头时透视放大，到 F96 再露眼。
            # 每拍为肩相对重心的偏移、翼轴旋角、透视倍率。
            dx,dy,arc,reach = lens.dolly(t*30,[
                (84, -4,-27,  14,0), (86, -4,-27, 15,.55),
                (88, -6,-26,  12,.88),(89,-14,-24, -23,.96),
                (90,-22,-17, -77,1.04),(91,-32, -5,-128,1.14),
                (92,-40,  8,-154,1.24),(93,-39,  9,-142,1.34),
                (94,-25, 16,-110,1.21),(95, -9, 45, -57,1.10),
                (96, -5, 80, -16,1.01),(98,-30,90,4,1)])
            lock = step(t,95/30,99/30)
            shoulder = lens.mix(body+np.array((dx,dy))*s,shoulder,lock)
            angle = arc+(angle-arc)*lock
            scale = s*reach
            stretch = lens.mix((1,1),stretch,lock)
        if scale>0:
            b['left'].draw(im,shoulder,scale,angle,stretch)
    else:
        shoulder = body + _turn(tilt) @ (np.array((106,53))*s)
        angle = .42*tilt+4+28*p.beat+3*sin(14*t)
        b['right'].draw(im,shoulder,s*open_,angle,
                        (1-.16*abs(p.beat),.96+.09*p.beat))


def _hang(im, p, t, body, s, tilt, b):
    # 绕过肩膀的瞬间换到 B 的腹面。两翼逆向错相，尾尖另有滞后。
    fling = step(t,4.4,4.75)
    base = _turn(tilt)*s
    sway = np.sin(14*t)*3+3*p.beat
    b['tail'].draw(im,body+base@(-54,-55),s,tilt+sway,(.93,.94))
    foot = _xy(t,p.feet[0])
    d = body+base@(-74,15)-foot
    if np.linalg.norm(d)>31*s:
        b['shank'].draw(im,foot,s*.8,_direction(d)-95,(1,np.linalg.norm(d)/(54*s)))
    b['foot'].draw(im,foot,s,_direction(d)+34,(1.14,1.14))
    grip = _xy(t,p.feet[1])
    wrist = grip + np.array((-9,21))*s
    arm = body + base @ (32,-51)
    d = arm-wrist
    if np.linalg.norm(d)>10*s:
        b['shank'].draw(im,wrist,s,_direction(d)-96,(1.16,np.linalg.norm(d)/(65*s)))
    b['chest'].draw(im,body,s,tilt,(1,1+.035*np.sin(13*t)))
    neck = body + base @ (35,142)
    angle = tilt*.68 - 16*pulse(t,3.94,4.13,4.29) + 9*fling
    face = _turn(angle)*s
    b['head'].draw(im,neck,s,angle,blink=((66,31),19,p.blink))
    b['crest'].draw(im,neck+face@(-2,82),s,angle+sway)
    b['jaw'].draw(im,neck+face@(77,52),s,angle-23*(1-p.gape))


def _back(im,p,t,a,b,toes,holds,shade):
    # 摄影机还在窗外。以先抓住的那只脚为原点，整只雀在石沿前，随前沿出画。
    f = t*lens.FPS
    near,far = (_xy(t,pt) for pt in holds)
    s = lens.W / lens.width_at(t,lens.mix(*holds,.5)) / 24
    edge = _direction(far-near)
    # 眼相对近爪的位置、仰角、躯干倾角。蹿起抓沿，吃重回落，眨眼再探。
    dx,dy,angle,lean = lens.dolly(f,[
        (173,-508,850, -9,-24), (175,-407,615, -9,-31),
        (177,-267,295, -6,-38), (180,-130, 27,  9,-46),
        (183,-114,-24, 12,-46), (185,-107, -6, 14,-40),
        (190, -78,-89, -6,-22), (194,  -9,-109,-10,  4),
        (197,   2,-111,-13,  4), (200,   2,-70,-12,  4)])
    eye = near + np.array((dx,dy))*s
    head = eye - _turn(angle)@(39,-30)*s
    base = _turn(lean)*s
    body = head - base@(53,-96)
    beat = 1-step(f,176,182)
    shade(im,body+(50*s,9*s),112*s,93*s,.28)

    # 远爪后到三格。先越过倒角再扣紧；胫骨从脚腕一直画到绒腹，不淡入爪子。
    def catch(grip,tap,tuck):
        reach = step(f,tap-5.4,tap-.35)
        over = pulse(f,tap-2,tap-1,tap)
        foot = np.array(lens.mix(body+base@tuck,grip,reach))
        foot += np.array((6,-32))*over*s
        shade(im,foot+(4*s,6*s),28*s,8*s,.54*step(f,tap-1,tap))
        return foot

    left = catch(near,181,(62,99))
    right = catch(far,184,(87,112))
    # 远腿收进腹下。升高时屈膝，避免远爪还在画内而胫骨已经越过画底。
    ankle = right+(-4*s,0)
    leg = body + base@(76,40-36*step(f,190,196)) - ankle
    b['shank'].draw(im,ankle,s,_direction(leg)-100,(.85,np.linalg.norm(leg)/(75*s)))
    a['tail'].draw(im,body+base@(-77,48),s,lean-9*beat)
    shoulder = body+base@(-3,-27)
    if beat:
        b['left'].draw(im,shoulder,s*(1.1-.96*step(f,178,182)),-18+98*beat)
    a['chest'].draw(im,body,s,lean)
    _look(im,a,head,s,angle,p.blink,.14+.3*step(f,186,191),10*beat+5*p.blink)
    a['wing'].draw(im,shoulder,s,lean+33*beat)
    toes.draw(im,right,1.38*s,edge)
    ankle = left+(-9*s,29*s)
    leg = body + base@(69,32) - ankle
    a['leg'].draw(im,ankle,s,_direction(leg)+70,(.9,np.linalg.norm(leg)/(53*s)))
    b['hook'].draw(im,left+(0,7*s),s,edge)


def build(art):
    cv2.setNumThreads(1)
    return animate(_upright(art[0]), _inverted(art[1]), _toes(art[2]))


def animate(a, b, toes, shade=_shadow):
    """原片绘制和手机部件导出共用肩、眼、喙、脚的动作与前后关系。"""
    # 从灰模两爪都扣牢的时刻取固定落点，伸爪阶段也用这两个世界坐标瞄准。
    holds = tumble.pose(184/lens.FPS).feet

    def draw(im,t):
        if 4.8<=t<5.74 or t>=6.67:
            return
        p = tumble.pose(t)
        if t>=5.74:
            _back(im,p,t,a,b,toes,holds,shade)
            return
        body = _xy(t,p.body)
        s = lens.W / lens.width_at(t,p.body) / 22
        axis = _direction(_xy(t,p.head)-body)
        tilt = (axis-76)*(1-step(t,4.4,4.75))+74*step(t,4.4,4.75)
        _wings(im,p,t,body,s,tilt,b,False)
        if t<3.1:
            _perch(im,p,t,body,s,axis,a,b,shade)
        else:
            _hang(im,p,t,body,s,tilt,b)
        _wings(im,p,t,body,s,tilt,b,True)
        if t>=3.02:
            hand = _xy(t,p.feet[1])
            grip = step(t,3.02,3.1)
            shade(im,hand+(4,6),37*s,11*s,.53*grip*(1-step(t,4.33,4.4)))
            b['hook'].draw(im,hand,1.13*s,-23*step(t,4.4,4.62),opacity=grip)

    return draw
