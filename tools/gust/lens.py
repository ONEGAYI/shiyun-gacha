"""V26 双版本共同摄影表。厘米，Z上、Y向室内，横向36mm；投影不依赖Blender。"""
from math import sqrt, sin, cos, radians
from functools import lru_cache

FPS=30
COUNT=300
W=720
H=1280

def step(t, a, b):
    u = min(1., max(0., (t-a)/(b-a)))
    return u*u*(3.-2.*u)


def pulse(t, a, b, c):
    return step(t,a,b) - step(t,b,c)


def mix(a,b,u):
    return tuple(x+(y-x)*u for x,y in zip(a,b))



def dolly(t, keys):
    """C1 三次 Hermite。各段沿同一世界轴而非画面坐标插值。"""
    for i in range(len(keys)-1):
        a,b = keys[i],keys[i+1]
        if t>b[0]:
            continue
        prev,nxt=keys[max(i-1,0)],keys[min(i+2,len(keys)-1)]
        u=max(0,(t-a[0])/(b[0]-a[0]))
        def component(j):
            m = (b[j]-prev[j])/(b[0]-prev[0]) if i else 0
            n = (nxt[j]-a[j])/(nxt[0]-a[0]) if i+2<len(keys) else 0
            return a[j]+(b[j]-a[j])*u*u*(3-2*u)+(b[0]-a[0])*u*(u-1)*((u-1)*m+u*n)
        return tuple(component(j) for j in range(1,len(a)))
    return keys[-1][1:]



# 时间、摄影机 XYZ、注视点 XYZ、焦距、滚转。没有切机位。
KEYS=[
    (0,   15,-62,19, -5,-7,10,48,-2),
    (.84, 16,-51,14, -5,-8,8,54,0),
    (1.58,17,-46,12, -3,-7,8,59,0),
    (2.15,17,-45,11, -3,-7,8,60,1),
    (2.52,14,-46,12, -2,-8,9,58,1),
    (2.88,8,-50,11, -1,-13,6,52,-3),
    (3.17,1,-55,4, 0,-17,1,46,-6),
    (3.60,-7,-61,-6, 0,-21,-6,46,-4),
    (3.95,-9,-62,-8, 0,-21,-7,47,-2),
    (4.23,-9,-62,-7, 0,-21,-6,47,-2),
    (4.54,-8,-65,-8, 0,-20,-9,46,0),
    (4.78,-7,-70,-6, 0,-18,-11,43,0),
    (5.19,-5,-79,10, 0,-9,7,40,1),
    (5.76,-3,-72,19, 0,-4,19,38,0),
    (6.15,0,-57,20, 0,-4,20,37,3),
    (6.45,1,-42,20, 0,1,19,36,5),
    (6.78,2,-17,19, 0,14,14,34,4),
    (7.03,3,0,18, 0,29,8,32,2),
    (7.32,4,7,18, 0,37,5,32,0),
    (7.90,6,11,19, 0,40,4,37,-1),
    (8.77,6,13,20, 0,41,3,45,0),
    (9.55,5,14,21, 0,41,3,46,0),
    (10,4.65,14.2,21, 0,41,3,46,0)]


@lru_cache(2048)
def lens(t):
    v=dolly(t,KEYS)
    return v[:3],v[3:6],v[6],v[7]


def opening(t):
    # 左右短窗错开约三格，略有回弹。
    def leaf(u):
        return 84*step(u,4.97,6.20)-8*step(u,6.20,6.49)+2*step(u,6.49,6.91)
    return leaf(t),leaf(t-.105)*.975


def unit(v):
    r=sqrt(sum(x*x for x in v))
    return tuple(x/r for x in v)


@lru_cache(2048)
def basis(t):
    eye,aim,lensmm,roll=lens(t)
    a,b,c=look=unit(tuple(x-y for x,y in zip(aim,eye)))
    u,v,_=unit((b,-a,0))
    side=u,v,0
    top=c*v,-c*u,b*u-a*v
    ca,sa=cos(radians(roll)),sin(radians(roll))
    right=tuple(x*ca+y*sa for x,y in zip(side,top))
    up=tuple(y*ca-x*sa for x,y in zip(side,top))
    return eye,look,right,up,lensmm


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def width_at(t,pt):
    eye,look,_,_,mm=basis(t)
    return 36.*dot(tuple(x-y for x,y in zip(pt,eye)),look)/mm


def project(t,pt):
    """返回全幅归一化 xy，左上为原点。相机后方不应投影。"""
    eye,look,right,up,mm=basis(t)
    d=tuple(x-y for x,y in zip(pt,eye))
    k=mm/(36.*dot(d,look))
    return .5+dot(d,right)*k,.5-dot(d,up)*k*W/H
