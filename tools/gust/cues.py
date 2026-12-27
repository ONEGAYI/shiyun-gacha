"""同一片银杏、一组飞溅、同一套纯拟音。"""
import math
from pathlib import Path
import sys
import wave
from lens import FPS, COUNT, step

RATE=48000


def leaf(t):
    u=step(t,2.62,3.04)
    v=max(0.,min(t,5.2)-3.04)
    return (-9.5+7*u+9*math.sin(3.5*v),-14-6*u-7*v,
            .12+.94*u-14*v-13*v*v,-14+47*u+132*v+48*math.sin(7*v))


def droplet(t,i):
    d=t-2.61-.012*(i%6)
    r=.07+.046*(i%4)
    u=max(0,min(.39,d))
    return (-2+math.sin(i*7.7)*(.55+24*u),-12-(21+3*i)*u,
            .1+(109+4*(i%4))*u-490.5*u*u,r*(step(d,0,.026)-step(d,.215,.29)))


def sound():
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lunch'))
    from foley import _Mix, TIP, BODY, EDGE, RUB, SLIP
    m=_Mix(COUNT/FPS,26)
    for pan in (-.68,.68):
        m.air(0,10,-35,(100,590),pan,.44,4)
        m.air(0,10,-42,(600,3500),pan,.35,11)
    for t in (.23,.43,.64,3.26,3.46,3.90,4.12,5.76,5.93):
        m.air(t,.19,-21,(145,1450),(-.21,.16),.3,21)
    m.cut(BODY,.8,-15,.96)
    for t,level in ((52/FPS,-13),(62/FPS,-14),(76/FPS,-12)):
        m.cut(TIP,t,level,1.40,.12)
    m.cut(SLIP,2.77,-14,1.09)
    m.water(2.598,.22,-21,.51,.11,.17,90)
    m.cut(EDGE,93/FPS,-13,.92)
    m.cut(RUB,4.36,-21,.91)
    m.air(4.39,.48,-18,(113,1160),(.18,-.13),.39)
    # 风在窗还虚掩的时候先响；布料擦过后迅速回到室内近场。
    m.air(4.56,3.57,-15,(82,590),(.31,-.21),.42,4)
    m.cut(RUB,5.33,-21,.53,.3)
    m.air(5.34,2.55,-19,(580,2900),(-.19,.31),.42,19)
    m.air(6.12,1.73,-11,(140,1220),(.7,-.52),.39,12)
    m.air(6.57,.81,-18,(1350,6600),(-.5,.68),.4,33)
    m.air(7.27,2.73,-29,(490,2600),.21,.53,12)
    m.water(7.85,1.9,-34,.65,-.39,.51,40)
    return m.bus*(.75/abs(m.bus).max())


def write(path):
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,RATE,0,'NONE',''))
        out.writeframes((sound()*32767).astype('<i2').tobytes())


if __name__=='__main__':
    write(Path(sys.argv[1]))
