"""早雀打滑。厘米制；动作共用秒表，网格仅在 build 时载入。"""
from dataclasses import dataclass
from math import cos, radians, sin, tau

from lens import step, pulse, dolly, mix


@dataclass(frozen=True)
class Pose:
    body: tuple
    angles: tuple      # Blender XYZ 角度，单位度
    neck: tuple        # 头相对肩颈
    head: tuple
    beak: tuple        # 上喙尖
    eye: tuple         # 朝画面一侧的眼眶
    feet: tuple        # 近脚、远脚，趾根在支撑面上的投影；倒挂时远脚单独受力
    swivel: tuple
    grip: tuple
    squash: float
    wing: float
    beat: float
    blink: float
    gape: float


def _rotate(point, angles):
    x, y, z = point
    a, b, c = map(radians, angles)
    y, z = y*cos(a)-z*sin(a), y*sin(a)+z*cos(a)
    x, z = x*cos(b)+z*sin(b), z*cos(b)-x*sin(b)
    return x*cos(c)-y*sin(c), x*sin(c)+y*cos(c), z


def _move(a, b):
    return tuple(x+y for x, y in zip(a, b))


# 重心、翻滚、低头、朝向。出沿一瞬还在伸颈，爪钩住后才绷直回摆。
_ROUTE = [
    (0,    -26, -24, 24,    -12,  4, 32),
    (.47, -11.6,-13, 11.8,    5,  6, 36),
    (.80,   -4.4,-9,  7.35,   0,-10, 24),
    (.89,   -4, -9,  6.24,    0,  2, 23),
    (1.09,  -4, -9,  7.76,    0, -5, 19),
    (1.5,   -4, -9,  7.5,     0, -7, 12),
    (2.15,  -4, -9,  7.5,     0, -3, 16),
    (2.24,  -4.5,-9,  6.08,   0,  2, 26),
    (2.30,  -4.1,-9,  7.1,    0, -3, 26),
    (2.42,  -2.9,-8.6,7.4,   -4, -6, 25),
    (76/30, -1.6,-8.3,7.12,   0,  4, 26),
    (2.61,  -1.5,-8.4,5.98,   0,  7, 24),
    (2.80,  -1.7,-12, 7.4,   12,-13, 30),
    (2.94,   -.5,-17, 6.8,   34,-16, 18),
    (3.07,    .4,-21.6,4.42,  75, -9,  2),
    (3.19,    .3,-24.5,-.5,  133, 13, -8),
    (3.34,   -1, -22.6,-8.6, 199, 34,-14),
    (3.56,  -2.55,-22.8,-7.3,181, 25,-12),
    (3.80,   -.4,-22.4,-8.6,193, 35,-15),
    (3.97,    .8,-22.5,-7.8,185, 28,-13),
    (4.13,    .1,-23.2,-7.55,178, 21,-16),
    (4.33,  -1.35,-22.2,-8.3,192, 32,-13),
    (4.4,   -1.6,-22.7,-8.8,198, 35,-14),
]

# 从左侧下方绕回。爪先搭沿，眼睛越过台面，视线随帘子抬起。
_RETURN = [
    (4.80, -6, -30, -85, 233,  3,   6),
    (5.22,-34, -35,-106, 305,-24,  26),
    (5.61,-23, -30, -59, 368,-28,  27),
    (5.9, -13.8,-24,-11, 358,-28,  26),
    (6.07,-13.6,-22.4,-3.8,358,-19, 19),
    (6.18,-13.1,-22.5,-4.6,363,-17, 19),
    (6.36,-11.5,-22,-3.5,360,-22, 26),
    (6.54,-8.42,-21.25,-1.65,358,-24, 29),
    (6.75,-10, -22, -4.3,360,-18, 30),
    (7.2, -13, -24,-16,360,-12, 30)
]


def _feet(t, body, hop):
    # 趾根贴台滑行，远爪刹住；近爪先出沿，在空中蹬了两下。
    land = step(t, .53, .8)
    jump = step(t, 2.30, 76/30)
    skid = step(t, 2.61, 3.1)
    off = step(t, 130/30, 4.4)
    near = mix((-2, -10, hop), (.4, -9.3, hop), jump)
    far = mix((-5.35, -7, hop), (-2.95, -6.4, hop), jump)
    near = mix(near, (-2.7, -19, 0), step(t, 2.61, 2.93))
    far = mix(far, (0, -16, 0), skid)
    near = mix(_move(body, (1.4,-1,-5.9)), near, land)
    far = mix(_move(body, (0,2,-5.9)), far, land)
    kick = pulse(t,3.29,3.5,3.81) + pulse(t,3.9,4.11,4.32)
    loose = _move(body, (-7.4-.7*kick,-1.5,1.8-2.9*kick))
    near = mix(near, loose, step(t,2.91,3.29))
    far = mix(far, (0,-18,.25), off)
    far = mix(far, _move(body,(1,3.6,5.6)), step(t,4.4,4.5))
    grip = (0., step(t,3.1,3.19)*(1-off))
    swivel = (-69+35*skid+157*step(t,3,3.34), -54*(1-skid))
    if t >= 4.8:
        feet = []
        holds = []
        for s, tap in ((-1,181/30), (1,184/30)):
            x = -5.9+s*1.32
            lift = step(t,tap-.16,tap-.07)
            over = step(t,tap-.07,tap)
            out = step(t,6.64,6.72)
            toe = mix(_move(body,(2*s,1,-5)), (x,-18.3,.64), lift)
            toe = mix(toe,(x,-16,0),over)
            toe = mix(toe,(x,-18.3,.64),out)
            feet.append(mix(toe,_move(body,(2*s,1,-5)),step(t,6.72,6.98)))
            holds.append(lift*(1-out))
        return tuple(feet), (0.,0.), tuple(holds)
    return (near, far), swivel, grip


def pose(t):
    peck = sum(pulse(t, hit-.12, hit, hit+.10) for hit in (52/30,62/30))
    cock = pulse(t,1.12,1.45,1.63)
    hop = max(0, 270*(t-2.3)*(76/30-t))
    x,y,z,roll,pitch,yaw = dolly(t, _ROUTE)
    if t > 4.4:
        d = min(.4,t-4.4)
        x, y, z = x-11*d, y-18.25*d, z-18*d-431.25*d*d
        roll, pitch, yaw = mix((roll,pitch,yaw), _RETURN[0][4:], step(t,4.4,4.8))
    if t >= 4.8:
        x,y,z,roll,pitch,yaw = dolly(t,_RETURN)

    angles = (roll,pitch+4*peck,yaw+(42-yaw)*peck)
    neck = (18*cock-28*pulse(t,6.21,6.54,6.69),
            -8*cock+5*peck+11*pulse(t,4,4.15,4.29)+9*pulse(t,5.9,6.2,6.56),
            13*peck-9*cock+8*step(t,6.14,6.42))
    center = _rotate((3.34,0,4.33),angles)
    bill = _rotate(_rotate((6.16,0,-.33),neck),angles)
    # 两下只点到合扇外表面；抬头和翻转都不靠挪脚。
    y += (-1.02-y-center[1]-bill[1])*peck
    body = (x-.70*peck,y,z+hop+.35*peck)
    head = _move(body,center)
    side = 1 if 90 < roll < 270 else -1
    eye = _move(head,_rotate(_rotate((2.25,side*3.47,.20),neck),angles))
    feet, swivel, grip = _feet(t,body,hop)
    squash = 1-.19*pulse(t,.77,.89,1.08)-.18*pulse(t,2.14,2.24,2.32)-.22*pulse(t,2.52,2.61,2.76)
    wing = (1-step(t,.74,1.02)+.32*pulse(t,2.2,2.43,2.6)
            +step(t,2.67,3.21)-step(t,5.81,6.12))
    beat = (sin(tau*4.6*(t-.54))*(1-step(t,.76,.93))
            +.8*pulse(t,2.78,2.99,3.27)
            +pulse(t,3.85,4.04,4.5)*sin(tau*5*(t-3.91))
            +pulse(t,5.06,5.56,6.02)*sin(tau*4.6*t))
    blink = sum(pulse(t,h-.052,h,h+.075) for h in (.89,1.23,2.07,2.6,3.34,4.16,6.18))
    gape = (.6*pulse(t,1.25,1.49,1.63)+pulse(t,2.8,3.14,3.4)
            +pulse(t,3.44,3.74,4.03)+pulse(t,4.12,4.37,4.85))
    return Pose(body,angles,neck,head,_move(head,bill),eye,feet,swivel,grip,
                squash,wing,beat,blink,gape)


def _foot(f, m, side):
    # 趾根铰点留在台面，掌骨绕铰点向下翻至石沿外面；不是一只踩平的脚旋转 90°。
    root = f._node('grip.'+side)
    for j in range(3):
        x = (j-1)*.69
        reach = 1.46-.29*abs(j-1)
        f._plume(f'toe.{side}.{j}', root, m['foot'], (1,0,0), [
            (x*.46,-.48,.24), (x*.52,-.34,.23,.18,.18),
            (x*.63,-.06,.39,.20,.20), (x*.71,.25,.41,.16,.16),
            (x*.85,.56*reach,.21,.165,.165), (x,.75*reach,.22,.184,.184),
            (x*1.07,.9*reach,.185,.11,.11), (x*1.08,reach,0)])
    hinge = f._node('hinge.'+side,root,(0,-.34,.25))
    f._oval('bridge.'+side,hinge,m['foot'],(0,-.35,0),(.45,.60,.20))
    palm = f._oval('palm.'+side,hinge,m['foot'],(0,-.81,0),(.39,.31,.25))
    f._plume('heel.'+side,palm,m['foot'],(1,0,0),[
        (0,.15,0), (0,-.17,0,.20,.20), (.08,-.50,-.06,.16,.16),
        (.2,-.82,-.015,.13,.13), (.26,-.98,-.025,.12,.12), (.32,-1.17,-.25)])
    leg = f._plume('leg.'+side,None,m['foot'],(1,0,0),[
        (0,0,0),(0,0,.05,.24,.24),(0,0,.20,.205,.205),
        (0,0,.63,.25,.25),(0,0,.95,.39,.39),(0,0,1)])
    leg.rotation_mode = 'QUATERNION'
    return root,hinge,leg


def build():
    import feather as f
    from mathutils import Vector, Quaternion, Euler

    materials = dict(cream=.78, cap=.235, sand=.68, back=.31, flight=.17, bark=.13,
                     ink=.06, bill=.045, foot=.105, light=.94)
    m = {k:f._clay(k,v) for k,v in materials.items()}
    m['eye'] = f._clay('eye',.012,.23)
    body = f._node('body')
    belly = f._oval('belly',body,m['cream'],(0,0,0),(5.6,4.6,5.1),48)
    f._nape(body,m)
    tail = f._tail(body,m)
    # V24 的面部在身体坐标系。把原点挪到颈部，下喙另设开口轴。
    neck = f._node('neck',body,(3.34,0,4.33))
    face = f._node('face',neck,(-3.34,0,-4.33))
    eyes = f._face(face,m)
    chin = next(o for o in face.children if o.name == 'Bird.chin')
    jaw = f._node('jaw',face,(7,0,3.74))
    chin.parent = jaw
    chin.location = -jaw.location
    sides = (('near',-1), ('far',1))
    feet = [_foot(f,m,side) for side,s in sides]
    wings = [f._wing(body,m,side,s) for side,s in sides]
    for shoulder, _ in wings:
        shoulder.rotation_mode = 'QUATERNION'

    def show(t):
        p = pose(t)
        body.location = p.body
        body.rotation_euler = tuple(map(radians,p.angles))
        rot = body.rotation_euler.to_matrix()
        neck.rotation_euler = tuple(map(radians,p.neck))
        jaw.rotation_euler.y = radians(26*p.gape)
        belly.scale.z = p.squash
        fall = step(t,2.92,3.32)-step(t,4.55,4.9)
        tail.rotation_euler.y = radians(-11*p.wing-5*p.beat+8*fall)
        tail.scale = (.85+.15*p.wing,1+.36*p.wing,1)
        for i, (_, s) in enumerate(sides):
            eye, gleam = eyes[i]
            eye.scale = (1,1-.59*p.blink,1-.89*p.blink)
            gleam.scale = (1,1-.44*p.blink,1-.98*p.blink)
            shoulder, fan = wings[i]
            spread = p.wing
            lift = (29+38*p.beat)*spread
            fly = Euler((0,radians(lift),radians(-s*54*spread))).to_quaternion()
            # 倒挂后两扇翼反向张开，弧顶再抢拍。平面外的拍动留出石沿空隙。
            target = (Quaternion((0,1,0),radians(141+3*s+18*p.beat))
                      @ Quaternion((0,0,1),radians(90*(s+1)-s*(11+10*p.beat))))
            # 近翼先撑开，在身体翻过轴线前完成展翅，避免两条等长旋转弧换向。
            brace = step(t,2.92,3.14)-step(t,4.55,4.9) if s == -1 else fall
            shoulder.rotation_quaternion = fly.slerp(rot.to_quaternion().inverted() @ target,brace)
            shoulder.scale = (1+.2*spread+.22*fall,1,1+.18*spread)
            for j, vane in enumerate(fan):
                vane.rotation_euler.y = radians((14-5.5*j)*spread)
            root, hinge, leg = feet[i]
            root.location = p.feet[i]
            root.rotation_euler.x = radians(-38*fall if s == -1 else 0.)
            root.rotation_euler.z = radians(p.swivel[i])
            hinge.rotation_euler.x = radians(90*p.grip[i])
            ankle = root.location + root.rotation_euler.to_matrix() @ (
                hinge.location + hinge.rotation_euler.to_matrix() @ Vector((0,-.81,0)))
            leg.location = ankle
            hip = rot @ Vector((.32,1.66*s,-3.8*p.squash))
            hip = hip.lerp(Vector((1,2.3,3.72) if s==1 else (-4,.4,1.5)),fall)
            returning = step(t,5.81,5.96)-step(t,6.7,6.98)
            hip = hip.lerp(Vector((3+s,2.4,.9)),returning)
            reach = body.location + hip - ankle
            leg.scale.z = reach.length
            leg.rotation_quaternion = reach.to_track_quat('Z','Y')

    return show
