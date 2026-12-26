"""流星几何、世界浮尘和子帧曝光。沿用 V12 的双速度镜头。"""
from math import sin, exp

import numpy as np
from sky import shot, smooth as ramp, project, position, AXIS


# V12 track.json 的触梁定位，720 × 1600 逻辑像素。局部帧 84 对应 F240。
# 局部帧 89 后星心不再单独跟踪，90–93 的提梁停在同一点。
STAR = ((350.561, 704.209), (353.068, 733.608), (356.017, 764.276), (358.441, 793.439), (359.79, 818.105), (360.104, 837.808))
HANDLE = ((351.496, 752.145), (353.551, 766.265), (356.202, 785.518), (358.486, 806.45), (359.793, 825.628), (360.103, 839.647), (360.0, 845.083))


def bell(a, w, x):
    return exp(-((x-a)/w)**2)


def geometry(n):
    if n>=240:
        f=n-156
        p=np.array(STAR[min(f,89)-84])
        p+=(np.array(HANDLE[min(f,90)-84])-p)*ramp(84,87,f)
        back=geometry(239.999)[2:4].astype('f')
        back+=(np.array([.28,-1.],dtype='f')-back)*ramp(240,246,n)
        radius=(39+7*ramp(54,84,f))*(1-.61*ramp(84,91,f))
        tail=(900+230*ramp(60,83,f))*ramp(91,84,f)
        power=ramp(39,53,f)*ramp(93,86,f)*1.38
        cold=1
        birth=0
        hit=bell(85,2.3,f)
        bend=-168*ramp(91,84,f)
        prism=bell(81,5.6,f)*.86
        R=197+99*ramp(73,86,f)
        back/=np.linalg.norm(back)
        return np.array([*p,*back,radius,tail,cold,birth,hit,bend,prism,R,power,0,0],np.float32)
    cam=shot(n)
    p=np.array([cam['x'],cam['y']])
    back=project(cam,cam['star']+AXIS)-p
    back/=np.linalg.norm(back)
    cold=ramp(32,67,n)
    birth=bell(19,3.9,n)
    hit=bell(80,4.1,n)+bell(241,2.3,n)
    radius=(4+9*ramp(0,17,n)+16*birth+9*ramp(49,89,n)
            -4*ramp(95,134,n)+9*ramp(132,203,n)+19*ramp(193,240,n))
    tail=(520+865*ramp(22,84,n)-610*ramp(98,146,n)+355*ramp(169,226,n))*ramp(16,51,n)
    power=(.22+1.2*ramp(0,17,n)+1.6*birth+1.2*bell(80,4.1,n)
           -.35*ramp(107,145,n)+.31*ramp(185,226,n))
    bend=67*sin(n*.045)-105*ramp(184,240,n)
    prism=bell(25,6,n)*.41+bell(76,8,n)*.87+bell(129,12,n)*.079+bell(237,5.6,n)*.86
    R=max(56,135+126*((n-19)/16 if n<=39 else ramp(66,83,n))+35*ramp(222,240,n))
    # 镜头暂时落后：星核先远去，热尾舒展开。追上时回到近景的光晕尺度。
    lag=ramp(132,165,n)*ramp(201,176,n)
    rush=ramp(176,191,n)*ramp(218,196,n)
    radius*=1-.37*lag+.055*rush
    power*=1-.14*lag
    tail+=468*lag+133*rush
    bend+=105*lag-95*rush
    breach=project(cam,position(80)) if 75<=n<=95 else (0.,0.)
    return np.array([*p,*back,radius,tail,cold,birth,hit,bend,prism,R,power,*breach],np.float32)


def motes():
    # 出云时镜头经过的水滴与浮尘固定在世界中，靠相机位移产生视差。
    samples=np.random.default_rng(612).random((305,5))
    p=[]
    for t,u,v,depth,_ in samples:
        c=shot(123+t*103)
        off=.125+.275*abs(2*u-1)
        p.append(c['eye']+(c['f']+c['r']*off*np.sign(u-.5)+c['up']*(v-.5)*1.5)*(1.58+depth*8.7))
    return np.array(p),samples[:,4]


def exposure_samples(n):
    # 云内 200°，追近时收短快门，星核与雾缘均按子帧采样。
    if n==0 or n>=240:return (float(n),)
    count=5 if 65<=n<=137 or 145<=n<=201 or n>=226 else 3
    shutter=(200/360)-.158*bell(192,8,n)
    return tuple(n+((s+.5)/count-.5)*shutter for s in range(count))
