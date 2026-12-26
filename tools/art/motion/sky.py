"""12 · 湖心留拍。机位和流星各有一条速度曲线。世界坐标 Y 向上，镜头围绕正在下落的流星转向。"""
from math import cos, sin, radians, tan
import numpy as np


def smooth(a, b, x):
    t = max(0., min(1., (x-a)/(b-a)))
    return t*t*(3-2*t)


# 同一组世界坐标驱动 Cycles 和体积云。仅平移和等比换算，不另拍第二条入画轨迹。
HIT=np.array([-.00587348097,1.292222149,0.])
AXIS=np.array([.295,1.,.087])
SCALE=(.0246+.00039*160)/(.374375)
CROWN=HIT+AXIS*(160*(.0246+.000195*160))
OFFSET=CROWN-[0.,SCALE,0.]


def world(blender):
    return (np.asarray(blender)-OFFSET)/SCALE


def studio(sky):
    return np.asarray(sky)*SCALE+OFFSET


def fall(n):
    if n<=80:
        u=n/80
        return np.array([0.,1.,0.])+AXIS*(14.25*(1-u*u)-1.45*(u-1))
    t=240-n
    # 先拉开纵深，再让相机追近。追拍期星核继续掉高度，不能随画面回提而离开把手。
    height=t*(.0246+.000195*t)*(1-.336*smooth(133,221,n)*smooth(240,222,n))
    height*=1+.106*smooth(132,163,n)*smooth(196,163,n)-.399*smooth(170,209,n)
    # 近景先让机位刹住，星核保有下降速度，最后几帧再压向接触点。
    final=t*(.009+.0156*np.exp(-t/4.4)+.00010*t)
    final+=.022*smooth(222,231,n)*smooth(240,235,n)
    height+=(final-height)*smooth(209,222,n)
    return world(HIT+AXIS*height)


# 继承 11 版三维轨道，重排沿轨道的速度。列：帧、俯角、方位、横滚、星核轴向距离、焦距像素、星核画内坐标。
# 131–165 落出画心，镜头没立刻跟；165–202 机位俯冲追近；随后机位先收，星核继续加速。
KEYS=np.array([
    [0,  78, -12,-10,13.4,1101,521,386],
    [14, 76, -24, -4,13.1,1098,516,401],
    [45, 64, -37,  8,11.6,1022,384,795],
    [68, 58, -26,  0,10.4, 923,294,971],
    [80, 54, -19, -6, 9.4, 865,321,889],
    [94, 50, -7, -8, 9.6, 849,386,703],
    [115,46, 10, -9,12.5, 914,483,512],
    [131,39.5, 22,-7,14.52,1000,538,415],
    [145,35, 28,-10,15.52,1080,514,513],
    [157,28, 29,-10,16.9,1150,446,755],
    [165,23, 27, -7,17.35,1170,404,839],
    [173,22, 23, -3,17.25,1186,385,801],
    [183,21, 14,  4,16.4,1235,393,682],
    [194,17,  5,  5,14.2,1350,448,494],
    [202,13, -1,  4,12.75,1475,487,436],
    [214, 8, -6,  1,10.40,1770,471,453],
    [225, 6, -7.7,-1,8.18,2180,421,484],
    [233, 4.65,-7.2,-.5,6.75,2350,382,536],
    [240, 4.045,-6.85,0,6.38,2391.934,350.561,704.209],
],float)
END_EYE=world([-.17647200019,1.337441061,1.468460457])
delta=fall(240)-END_EYE
KEYS[-1,4]=np.linalg.norm(delta)/(1+((350.561-360)**2+(704.209-800)**2)/KEYS[-1,5]**2)**.5
STEPS=np.diff(KEYS[:,0])
rates=np.diff(KEYS[:,1:],axis=0)/STEPS[:,None]
slopes=np.zeros_like(KEYS[:,1:])
for i in range(1,len(KEYS)-1):
    u,v=rates[i-1],rates[i]
    slopes[i]=np.divide(2*u*v,u+v,out=np.zeros_like(u),where=u*v>0)
slopes[0]=rates[0]*.5
slopes[-1]=[-.03,-.06,0,-.014,0,-7,49]


def track_pose(n):
    j=max(0,min(len(KEYS)-2,np.searchsorted(KEYS[:,0],n)-1))
    t=(n-KEYS[j,0])/STEPS[j]
    h=t*t*(3-2*t)
    pitch,az,bank,distance,pixels,x,y=(KEYS[j,1:]*(1-h)+KEYS[j+1,1:]*h+
        STEPS[j]*t*(1-t)*((1-t)*slopes[j]-t*slopes[j+1]))
    p,yaw,roll=map(radians,(pitch,az,bank))
    star=fall(n)
    f = np.array([-sin(yaw)*cos(p),-sin(p),-cos(yaw)*cos(p)])
    r = np.array([cos(yaw),0,-sin(yaw)])
    up = np.cross(r, f)
    r, up = r*cos(roll)+up*sin(roll), up*cos(roll)-r*sin(roll)
    eye = star - distance*(f+(x-360)/pixels*r+(800-y)/pixels*up)
    return dict(n=n,star=star,pitch=pitch,f=f,r=r,up=up,pixels=pixels,eye=eye,
                depth=distance,x=x,y=y)


def project(camera, pos):
    d = pos - camera['eye']
    z = np.maximum(.025,d @ camera['f'])
    return np.stack((360+camera['pixels']*(d@camera['r'])/z,800-camera['pixels']*(d@camera['up'])/z),axis=-1)


# 实际帧、摄影机所在的轨道刻度及导数、星核所在的轨道刻度及导数。
# 两端以 1× 的回放速度接回原片。中间不取整，每一帧都计算新的相机变换。
TIMING=np.array([
    [108,108,1,108,1],
    [119,119,.93,118.7,.83],
    [130,125.8,.41,123.52,.385],
    [137,128.42,.34,126.93,.71],
    [144,130.6,.29,133,.94],
    [151,132.6,.31,140.3,1.32],
    [162,136.6,.40,157.6,1.43],
    [170,140,.50,165.7,.87],
    [175,143.68,1.14,169.5,.78],
    [181,153.83,2.16,173.38,.76],
    [186,165.5,2.40,178.2,1.11],
    [192,179.35,2.18,185.5,1.36],
    [198,191.04,1.83,194.48,1.49],
    [205,201.8,1.32,203.3,1.13],
    [215,214.3,1.19,214.4,1.12],
    [221,221,1,221,1],
],float)


def phases(n):
    if n<=TIMING[0,0] or n>=TIMING[-1,0]:return n,n
    j=np.searchsorted(TIMING[:,0],n)
    a,b=TIMING[j-1],TIMING[j]
    dt=b[0]-a[0]
    t=(n-a[0])/dt
    h=t*t*(3-2*t)
    def clock(k):
        return a[k]*(1-h)+b[k]*h+dt*t*(1-t)*((1-t)*a[k+1]-t*b[k+1])
    return clock(1),clock(3)


def position(n):
    return fall(phases(n)[1])


def shot(n):
    travel,source=phases(n)
    c=track_pose(travel)
    c.update(n=n,travel=travel,source=source)
    # 追近时稍微压镜留住前沿，让星先越过高点再被摄影机追回。
    tilt=4.92*smooth(173,187,n)*smooth(210,195,n)
    if tilt:
        angle=radians(tilt)
        f,up=c['f'],c['up']
        c['f']=f*cos(angle)-up*sin(angle)
        c['up']=up*cos(angle)+f*sin(angle)
        c['pitch']+=tilt
    if travel!=source or tilt:
        # 摄影机刻意迟跟。星核始终受同一条物理路径约束，重新投影到当前机位。
        star=fall(source)
        x,y=project(c,star)
        c.update(star=star,x=x,y=y,depth=float((star-c['eye'])@c['f']))
    return c
