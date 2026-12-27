"""厘米标尺的表演分镜。脚端沿手柄局部滑动，失手后才交给重力。"""
from math import sin, cos, radians, exp, pi
from types import SimpleNamespace

FPS = 30
COUNT = 9 * FPS
PECK = (1.70, 2.07, 2.53)


def step(t, a, b):
    u = min(1., max(0., (t-a)/(b-a)))
    return u*u*(3.-2.*u)


def pulse(t, a, b, c):
    return step(t,a,b) - step(t,b,c)


def mix(a,b,u):
    return tuple(x+(y-x)*u for x,y in zip(a,b))


def pin(angle, d):
    r = radians(angle)
    return -16 + d*cos(r), -9.5, 33 - d*sin(r)


def pose(t):
    land = step(t,.16,.82)
    bounce = pulse(t,.77,.90,1.08)
    peck = sum(pulse(t,hit-.117,hit,hit+.107) for hit in PECK)
    windup = sum(pulse(t,hit-.245,hit-.14,hit) for hit in PECK)
    turn = step(t,1.07,1.57)-step(t,2.57,3.22)
    # 第三声前腾空向柄端挪 3 cm，落脚时加大力臂；轻柄先回弹，再过止点。
    kick = pulse(t,2.10,2.23,2.32)
    airborne = step(t,2.32,2.37)-step(t,2.49,2.53)
    hop_z = max(0,490.5*(t-2.32)*(2.53-t))
    stamp = pulse(t,2.50,2.575,2.76)
    reach = 3*step(t,2.32,2.53)
    tip = step(t,2.53,3.115)
    skid = step(t,3.14,3.62)
    hang = step(t,3.34,3.83)
    haul = pulse(t,3.81,4.05,4.32)
    free = step(t,4.32,4.42)
    back = step(t,6.22,6.70)
    gust = step(t,4.80,5.62)*(1-.65*step(t,6.39,7.34))
    opening = 81*step(t,5.16,6.49)-5.2*step(t,6.49,6.82)+1.2*step(t,6.82,7.08)
    # 初落的预紧行程，三下蹬腿带出短舌，越过止点后柄端多荡一次。
    angle = (3.0*step(t,.79,.96)+3.8*bounce+2.4*peck+1.5*step(t,1.70,2.12)
             -2.35*airborne+45*tip-3.5*pulse(t,3.19,3.32,3.51)+10*skid-4.2*haul
             -5.8*pulse(t,4.32,4.51,4.84)-2.8*free)
    trailing = pin(angle,11.5+reach+3.4*step(t,3.14,3.43))
    lead = pin(angle,16+reach+1.05*step(t,3.28,3.54))
    root = pin(angle,13.75+reach+3.3*skid)
    yaw = 7+59*turn+8*peck-24*pulse(t,1.78,1.90,2.03)-28*tip+12*hang+76*back
    tilt = 8-8*turn+10*windup-20*tip-109*hang+26*haul
    squash = 1-.16*kick-.17*stamp-.20*bounce+.08*pulse(t,1.03,1.25,1.52)-.10*windup+.06*skid
    y = -9.5-.32-1.15*windup-1.7*tip-2.4*(1-step(t,.64,1))
    y += (-9.5*sin(radians(yaw))-y)*peck
    body = (root[0]-25*(1-land)+1.42*tip-.45*windup,
            y-6*(1-land),
            root[2]+7.75+hop_z-1.50*kick-1.45*stamp+(1-land)*(14+5*sin(4.5*t))-1.55*bounce-.76*windup
            +.46*sin(7*t)*(1-turn)+.48*peck)
    # 重心越过把手。以末爪为支点从杆外侧翻下，企图扑回时做一次短弧。
    arc = radians(137*hang-24*haul)
    hooked = (lead[0]+2.2+4.15*sin(arc), lead[1]-2.3-4.6*hang,
              lead[2]+7.15*cos(arc)+1.55*haul)
    body = mix(body,hooked,step(t,3.17,3.48))
    if t>4.32:
        fall = min(.4,t-4.32)
        bx,by,bz = pose(4.32).body
        body = (bx+10*fall,by-14*fall,bz-12*fall-490.5*fall**2)
        tilt -= 161*step(t,4.32,4.69)
    if t>5.0:
        # 由窗台外低飞回来。头先探、再收翅，最后望向蒸包。
        hop = pulse(t,6.35,6.64,6.92)
        rise=step(t,6.15,6.56)
        body = (-12.4+2.9*back,-19+12.1*step(t,6.565,6.82),
                -74+80.8*rise+2.65*hop-.7*pulse(t,6.82,6.91,7.18))
        tilt = 9-21*back+10*pulse(t,6.92,7.05,7.3)
        yaw = 27+35*step(t,6.68,7.02)
    flap = sin(39*t)
    wing = max((1-step(t,.60,.99))*(.57+.42*flap),
               (.62+.36*sin(34*t))*pulse(t,3.12,3.47,3.84),
               (.74+.26*flap)*pulse(t,3.81,4.05,4.55),
               (.59+.39*flap)*pulse(t,6.14,6.44,6.95))
    grips = []
    feet = []
    for i,foot in enumerate((lead,trailing)):
        off = step(t,3.33,3.58) if i==1 else free
        f = (foot[0]-25*(1-land), foot[1]-6*(1-land),
             foot[2]+hop_z+(1-land)*(14+5*sin(4.5*t)))
        # 松开的脚随肚子翻转；抓回去只够到柄外，不凭空再落脚。
        a = radians(tilt)
        x,y,z = body
        f = mix(f,(x+6.65*sin(a)+1.8*i-1.4+2*haul, y-1.4+2.1*i+2*haul,
                   z-6.65*cos(a)+2.2*haul),off)
        feet.append(mix(f,(-7.8-3.4*i,-6.9,-.85),step(t,6.575,6.81)))
        grips.append(step(t,.73,.84)*(1-off)*(1-airborne))
    blink = sum(pulse(t,h-.054,h,h+.074) for h in (.91,1.43,2.54,3.71,4.21,6.88))
    return SimpleNamespace(t=t, angle=angle, opening=opening, gust=gust, body=body,
                           yaw=yaw, tilt=tilt, squash=squash, feet=feet, wing=wing,
                           blink=blink, grip=grips)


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


def camera(t):
    # eye, look, 36mm 横向感光面焦距，横滚角。扣舌插入镜头在 F82..93。
    if t<82/FPS:
        keys=[(0,10,-71,48,-7,-7,37,51,-3),
              (.86,15,-64,44,-6.5,-8,38,54,0),
              (1.35,23,-57,43,-4,-8,39,60,0),
              (2.23,34,-40,43,-2,-7,39,61,0),
              (2.73,21,-48,40,0,-8,36,63,2)]
    elif t<94/FPS:
        keys=[(2.733,-38,-33,45,-21,-9.5,34.4,52,3),
              (3.133,-36,-31,45,-21,-9.5,37.5,51,0)]
    else:
        keys=[(3.13,-8,-55,37,-5,-9,27,52,1),
              (3.39,-14,-52,29,-5,-9,23,53,-3),
              (3.82,-26,-48,14,-2,-12,13,55,-5),
              (4.1,-26,-47,14,-2,-12,14,56,-4),
              (4.32,-24,-48,14,-2,-12,12,55,-3),
              (4.62,-20,-50,10,-2,-11,5,49,-2),
              (4.98,-13,-66,19,-4,-7,16,44,0),
              (5.48,-5,-69,29,-6,0,27,44,1),
              (5.89,-14,-58,31,-10,-1,28,45,6),
              (6.133,-14,-44.75,36,-11,-2,24,42,8),
              (6.20,-14,-45.45,34.4,-10,-2,23,42,8),
              (6.267,-14,-45.75,32,-10,-2,21,42,7),
              (6.56,-7,-31,17,-6,2,9,34,0),
              (6.94,-2,-24,16,-5,6,8,33,-2),
              (7.27,1,-17,18,-2,19,5,34,0),
              (7.95,6,-4,23,0,40,2,43,1),
              (8.58,7,3,24,0,41,2,47,0),
              (9.0,7,4,24,0,41,2,47,0)]
    v=dolly(t,keys)
    # 倒挂的翼尖向右甩出，机位跟着支点平移，给反扑留出右侧空间。
    follow=step(t,3.13,3.61)-step(t,4.32,4.91)
    eye=(v[0]+4.8*follow,v[1]-2.2*follow,v[2])
    aim=(v[3]+6.5*follow,v[4]-3.6*follow,v[5])
    return eye,aim,v[6]-8*follow,v[7]


def streamer(t):
    """从左窗帘结引出的绸带，按弧长递推以免掠镜时突然拉长。"""
    # 风把带尾拉到最大张力才开始卷回。翻边据此在相机前保留数格。
    t,=dolly(t,[(0,0),(5.,5.),(6.,6.),(6.16,6.16),(6.33,6.24),(6.64,6.64),(9,9)])
    pos=(-16.,5.,59.)
    out=[pos]
    for k in range(56):
        u=(k+.5)/56
        w=step(t,5.39+.23*u,6.16+.18*u)
        whip=step(t,6.11+.08*u,6.58+.18*u)
        a=radians(3*sin(5*u+3*t)+w*(60+45*whip+15*sin(10*u-11*t)))
        b=radians(7*sin(11*u-8*t)+w*(3-26*whip))
        x,y,z=pos
        pos=x+sin(b),y-cos(b)*sin(a),z-cos(b)*cos(a)
        out.append(pos)
    return out
