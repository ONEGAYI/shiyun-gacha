"""V26.4 用已选的四幅原画和一张空桌做逐层动画。"""
from pathlib import Path
import argparse
from math import cos, sin, pi, radians
import cv2 as cv
import numpy as np

from lens import project, width_at, step, pulse, FPS, COUNT, W, H
import cues

ROOT=Path(__file__).resolve().parents[2]/'art/gust'
cv.setNumThreads(1)


def read_art(root,*,with_plate=True):
    # 旧版 --root 传入 V25 与 V26.2 的共同归档根；仓库原画按角色命名。
    archive=root/'v25/keyframes'
    if archive.is_dir():
        files=sorted(archive.glob('*.png'))
        if len(files)!=4:
            raise ValueError('需要 V25 01–04 四张原画')
        room=root/'v26.2/art/room.png'
    else:
        files=[root/f'{name}.png' for name in 'abcd']
        room=root/'room.png'

    def load(p):
        a=cv.imdecode(np.fromfile(p,np.uint8),cv.IMREAD_COLOR)
        if a is None or a.shape!=(1672,941,3):
            raise ValueError(str(p)+'：原画需为 941×1672')
        a.flags.writeable=False
        return a
    a,b,c=map(load,files[:3])
    return (a,b,c,load(files[3]) if with_plate else None),load(room)


def plate_cut():
    # 以第四张原画中碟沿和三只包子的轮廓为切线。两侧被原构图裁掉的部分补弧收口。
    mask=np.zeros((1672,941),np.uint8)
    cv.ellipse(mask,(469,905),(468,283),0,0,360,255,-1,cv.LINE_AA)
    outline=[(66,820),(79,785),(100,748),(121,725),(154,697),(201,670),
             (243,650),(255,639),(279,635),(303,642),(327,652),(350,673),
             (384,693),(413,710),(441,744),(451,768),(476,766),(492,769),
             (502,744),(523,705),(553,682),(595,657),(648,633),(682,618),
             (714,624),(731,640),(767,656),(798,679),(828,713),(852,760),
             (859,808),(795,904),(151,912)]
    cv.fillPoly(mask,[np.array(outline,np.int32)],255,cv.LINE_AA)
    return cv.GaussianBlur(mask,(7,7),1.65)


def point(t,xyz):
    x,y=project(t,xyz)
    return round(x*W),round(y*H)


def fan_pose(t):
    if t>4.85:
        return
    x,y,z,angle=cues.leaf(t)
    cx,cy=point(t,(x,y,z))
    r=round(2.0*W/width_at(t,(x,y,z)))
    if not (-2*r<cx<W+2*r and -2*r<cy<H+2*r):
        return
    a=radians(angle)
    k=.60+.29*sin(10*t)*step(t,2.68,3.2)
    return cx, cy, r, a, k


def fan(im,t):
    pose = fan_pose(t)
    if pose:
        fan_shape(im, *pose)


def fan_shape(im,cx,cy,r,a,k):
    def ray(rad,ang):
        u=rad*r*sin(ang)
        v=rad*r*cos(ang)*k
        return round(cx+u*cos(a)+v*sin(a)),round(cy+u*sin(a)-v*cos(a))
    # 扇面细脉和不齐的齿边。
    arc=[ray(1+.024*sin(i*2.3)-.28*np.exp(-.55*i*i),i*.055) for i in range(-22,23)]
    cv.line(im,(cx,cy),ray(-.55,-.1),(64,132,189),max(1,r//19),cv.LINE_AA)
    cv.fillPoly(im,[np.array([(cx,cy)]+arc,np.int32)],(69,175,238),cv.LINE_AA)
    for pt in arc[::2]:
        cv.line(im,(cx,cy),pt,(124,214,255),1,cv.LINE_AA)
    cv.polylines(im,[np.array(arc,np.int32)],False,(170,230,254),1,cv.LINE_AA)


def droplets(im,t):
    for i in range(10):
        x,y,z,r=cues.droplet(t,i)
        if r<.005:
            continue
        xy=point(t,(x,y,z))
        sz=max(1,round(W*r/width_at(t,(x,y,z))))
        cv.ellipse(im,xy,(sz,round(1.35*sz)),-24,5,156,(250,241,212),1,cv.LINE_AA)
        cv.circle(im,(xy[0]-sz//3,xy[1]-sz//2),max(1,sz//3),(219,249,255),-1,cv.LINE_AA)


def steam(im,t,cx,cy,w):
    # 两道上升、卷曲、退散的薄汽。稀疏矢量笔触在半分辨率上扩散。
    mist=np.zeros((H//2,W//2),np.uint8)
    for side in (-1,1):
        for j in range(7):
            phase=.22*j+.63*side
            last=None
            for i in range(62):
                s=i/61
                u=t*3.2-7*s+phase
                alpha=sin(pi*s)**1.3*(.64+.36*sin(13*s-5*t+phase))
                x=cx+w*(.15*side+.042*sin(u)+.064*s*sin(1.24*u)+.027*sin(phase+12*s)+.076*s*s)
                y=cy-w*(.227+.51*s+.066*abs(side)+.023*cos(u*1.72))
                xy=(round(x*.5),round(y*.5))
                if last:
                    cv.line(mist,last,xy,int(185*alpha),2,cv.LINE_AA)
                last=xy
    m=cv.GaussianBlur(mist,(0,0),2.4)
    n=cv.GaussianBlur(mist,(0,0),8.7)
    haze=cv.resize(cv.addWeighted(m,.35,n,.35,0),(W,H))
    return cv.add(im,cv.merge([haze,haze,haze]))


def shadow_pose(t):
    # 落在桌角的逆光剪影：两根额羽先入画，啄一下又定住。
    rise=step(t,7.74,8.54)
    cock=pulse(t,8.47,8.83,9.21)
    nod=pulse(t,9.15,9.31,9.50)
    x=round(W*(.008+.102*rise+.008*cock))
    y=round(H*(1.21-.287*rise+.008*nod-.009*cock))
    theta=radians(-11+7*nod-8*cock)
    return x, y, theta, nod


def shadow_shape(a,t,x,y,theta,nod):
    def pt(dx,dy):
        return round(x+dx*cos(theta)-dy*sin(theta)),round(y+dx*sin(theta)+dy*cos(theta))
    cv.ellipse(a,pt(-32,93),(100,140),26,0,360,255,-1,cv.LINE_AA)
    cv.ellipse(a,(x,y),(89,79),0,0,360,255,-1,cv.LINE_AA)
    for i in range(2):
        cv.fillConvexPoly(a,np.array([pt(72,-23 if i==0 else 1),pt(150,(-19 if not i else 11)+i*7*nod),pt(72,-1 if i==0 else 19)],np.int32),255)
    for side in (-1,1):
        prev=pt(-14,-72)
        for j in range(1,17):
            u=j/16
            p=pt(-14+side*(49 if side>0 else 38)*u**1.7-14*u-6*sin(6*t)*u,
                 -72-(41 if side>0 else 55)*(2*u-u*u))
            cv.line(a,prev,p,255,round(12-7*u),cv.LINE_AA)
            prev=p


def shadow(t,*,scale=1.,center=(W*.5,H*.55)):
    a=np.zeros((H+160,W),np.uint8)
    shadow_shape(a,t,*shadow_pose(t))
    # 雀影落在桌上，随桌面一起被拍进来，画幅之外留余量给影子的肩。
    x0,y0=project(10.,(0,41,.2))
    tx,ty=center
    mat=np.float32([[scale,0,tx-x0*W*scale],[0,scale,ty-y0*H*scale]])
    ink=cv.warpAffine(a,mat,(W,H))
    return cv.GaussianBlur(ink,(0,0),2.55).astype(np.float32)/255


def arrive(t):
    """满帘时收住俯角，揭晓与室内整景共用一段延续到片尾的缓推。"""
    cover=step(t,201/FPS,213/FPS)
    ref=t+(10.-t)*cover
    # 三次曲线以非零速度接住掀帘，收尾速度为零，中间不重新加一脚。
    u=min(1.,max(0.,(t-7.1)/2.9))
    drift=cover*(1.-u)**2*(1.+.93*u)
    return ref,drift


def framing(t):
    ref,drift=arrive(t)
    x,y=project(ref,(0,41,.2))
    w=W*24/width_at(ref,(0,41,.2))*(1.-.169*drift)
    return x*W+4*drift,y*H+19*drift,w


def wall_and_table(empty, xx, yy, y, z, light):
    grid=xx/W-.5
    depth=np.clip((yy/H-.23)/.36,0,1)
    zoom=1.012+.21*z+.085*depth*z
    sx=grid/zoom+.5+.028*(1-z)*(depth-.52)
    sy=(yy/H-y)/zoom+.55+.016*(1-z)*(1-depth)
    bg=cv.remap(empty,sx*940,sy*1671,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
    bg=cv.GaussianBlur(bg,(0,0),1.2+z*.9)
    # 林隙的长条暖光：轻轻减弱透在雀喙后面的深色棂影，不漂白木纹。
    dy=yy-(1115+.20*xx+18*z)
    shaft=np.clip(1.35-(dy/91)**2,0,1)*np.clip((350-xx)/95,0,1)*light
    lux=shaft*np.clip((202-bg.mean(axis=2))/95,0,1)
    return np.minimum(255,bg.astype(np.float32)+lux[...,None]*np.array([66,83,78],np.float32))


def kitchen_layer(d,empty):
    """d 为原片餐盘；手机端传 None，只留桌面、晨光和动态雀影。"""
    mask=plate_cut() if d is not None else None
    yi,xi=np.indices((H,W),dtype=np.float32)

    def draw(t):
        if t<6.58:
            return np.full((H,W,3),(115,127,143),np.uint8)
        ref,_=arrive(t)
        x,y=project(ref,(0,41,.2))
        cx,cy,w=framing(t)
        k=w*width_at(ref,(0,41,.2))/(24*W)
        # 只作一次坐标反投影，瓷盘、桌面和后墙共用同一台摄影机。
        xx=(xi-cx)/k+x*W
        yy=(yi-cy)/k+y*H
        z=step(ref,7.,9.68)
        bg=wall_and_table(empty,xx,yy,y,z,step(t,8.,8.52))
        # 盘底的椭圆接触影和餐品同进退，手机端由实时食器投影。
        ambient=0.
        if d is not None:
            oc=np.zeros((H,W),np.uint8)
            cv.ellipse(oc,(int(cx+w*.021),round(cy+w*.135)),
                       (round(w*.46),round(w*.179)),0,0,360,174,-1,cv.LINE_AA)
            ambient=cv.GaussianBlur(oc,(0,0),max(5,w*.029)).astype(np.float32)[...,None]/255.
        ink=shadow(t,scale=k,center=(cx,cy))
        shade=np.array([.27,.47,.51],np.float32)
        bg=np.clip(bg.astype(np.float32)*(1-ambient*.69-ink[...,None]*shade)
                   +ink[...,None]*np.array([12,0,0],np.float32),0,255).astype(np.uint8)
        if d is None:
            return bg
        # 过窗时俯角到位。露出后只随全景一起推近。
        v=(yi-cy)/w
        u=(xi-cx)/w
        px=470+u*941*(1+.115*v*(1-z))+(1-z)*30*v
        py=905+v*941*(1+.19*(1-z))+(1-z)*17*u
        # 只在餐具像素范围取样，避免把原图的静态窗帘和雀影带入。
        plate=cv.remap(d,px,py,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
        alpha=cv.remap(mask,px,py,cv.INTER_LINEAR).astype(np.float32)[...,None]/255
        result=(bg*(1-alpha)+plate*alpha).astype(np.uint8)
        return steam(result,t,cx,cy,w)
    return draw


def sequence(root,*,with_plate=True):
    import paint_garden, paint_tumble, paint_veil
    paintings,empty=read_art(root,with_plate=with_plate)
    interior=kitchen_layer(paintings[3],empty)
    inside,front=paint_veil.build(paintings)
    outside=paint_garden.build(paintings)
    bird=paint_tumble.build(paintings)

    def frame(index):
        if not 0<=index<COUNT:
            raise ValueError(index)
        t=index/FPS
        im=interior(t)
        inside(im,t)
        if t<6.82:
            outside(im,t)
            if t<6.72:
                bird(im,t)
            if t<4.85:
                fan(im,t)
            if 2.59<t<3.02:
                droplets(im,t)
        front(im,t)
        return im
    return frame


def main():
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--root',type=Path,default=ROOT,help='原画目录，或包含 v25 和 v26.2 的归档根')
    p.add_argument('--frames',type=int,nargs='+')
    opts=p.parse_args()
    opts.folder.mkdir(parents=True,exist_ok=True)
    frame=sequence(opts.root)
    for f in opts.frames or range(COUNT):
        im=frame(f)
        if im.dtype!=np.uint8 or im.shape!=(H,W,3):
            raise ValueError(f)
        ok,out=cv.imencode('.png',im,[cv.IMWRITE_PNG_COMPRESSION,1])
        if not ok:
            raise RuntimeError(f)
        out.tofile(opts.folder/f'{f:04d}.png')
        if f%10==0:
            print(f'{f:03}/{COUNT}',flush=True)


if __name__=='__main__':
    main()
