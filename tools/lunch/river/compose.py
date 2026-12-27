"""渲染青花釉下画、公共片首与合片。不从以前的 MP4 解码或用补帧生成新片。"""
from pathlib import Path
import os
import sys
import argparse
import wave
import subprocess

for library in ('OPENBLAS_NUM_THREADS','NUMBA_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[library]='1'
import cv2
import numpy as np
from PIL import Image
cv2.setNumThreads(1)
BASE=Path(__file__).resolve().parent
sys.path.insert(1,str(BASE.parent))
sys.path.insert(2,str(BASE.parents[1]/'art/porcelain'))

from motion import ease, FPS, DURATION, LAND, rig, frame_point, DISH, mount
import glaze as g
from foley import _Mix,_shore,_glaze,TIP,BODY,RUB,STICK,EDGE,KNOCK, RATE
from shoot import Cut, validate_frame, encode, mux
from glaze_pair import exposure
from through_window import _portal
from porcelain_in import render as entrance
from studio import Studio,W,H

BEGIN={'A':258,'B':186}
CUTS={'A':Cut('22.1','一匙载舟',5.05,DURATION,FPS),
      'B':Cut('22.2','穿窗入席',4.95,DURATION,FPS)}
TOTAL=round(FPS*DURATION)


def wide_canal():
    """用同一组景物和投影画出视锥之外的两翼，落到匙内时自然露出。"""
    # 为微距镜头预留 810 px 左右余幅和 372 px 上下余幅。
    pad,bleed=405,372
    img=np.zeros((H+2*bleed,W+4*pad,3),'f')
    weight=np.zeros(img.shape[:2],'f')
    for row in (1,0,2):
        top=bleed*row
        wy=np.arange(H)
        mask=g.clip(wy/72) * g.clip((H-1-wy)/72)
        if row == 0:mask[:bleed]=1
        if row == 2:mask[-bleed:]=1
        for i in (2,1,3,0,4):
            px=i*pad
            rgb=np.asarray(g.canal(4.30,shift=(2-i)*pad,rise=(1-row)*bleed,print_ink=True))
            wx=np.arange(W)
            alpha=g.clip(wx/62) * g.clip((W-1-wx)/62)
            if i==0:alpha[:pad]=1
            if i==4:alpha[-pad:]=1
            w=mask[:,None]*alpha[None,:]
            img[top:top+H,px:px+W]+=w[...,None]*rgb
            weight[top:top+H,px:px+W]+=w
    mural=Image.fromarray(g.byte(img/weight[...,None]))
    # 正中央保留刚刚游过的原画；只有画外的余幅通过羽化接边。
    k=g.clip(np.minimum(np.minimum(g.X, W-1-g.X),np.minimum(g.Y,H-1-g.Y))/45.)
    mural.paste(canal(4.30), (2*pad,bleed),Image.fromarray(g.byte(255*k*k*(3-2*k))))
    return mural


def center_patch(image):
    x=(image.width-W)//2
    y=(image.height-H)//2
    return image.crop((x,y,x+W,y+H))


def ornaments(out):
    from rice_spoon import surface
    p=surface(True)
    # 按圆唇至内壁的真实弧长绘制回纹。柄端和尖端用纵向距离封口。
    arc=np.cumsum(np.r_[np.zeros((len(p),1)).T,
                        np.linalg.norm(np.diff(p,axis=1),axis=2).T].T,axis=1)
    px=np.linspace(0,192,1400,dtype='f')[None,:]
    py=np.linspace(0,224,2400,dtype='f')[:,None]
    def field(matrix):
        return cv2.remap(np.asarray(matrix,'f'), *np.broadcast_arrays(px,py),
                         cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    d=field(np.minimum(arc-arc[:,48,None],arc[:,144,None]-arc))
    x,y,z=[field(m) for m in np.moveaxis(p,-1,0)]
    seed=np.random.default_rng(613)
    noise=cv2.resize(seed.normal(0,1,(702,385)).astype('f'),(1400,2400))
    def line(v,mid,r):
        return np.clip((r-abs(v-mid))/.009+.5,0,1)
    # 留细白水路，钴蓝和少量描金；渲染时相机能看见柄槽内的两道弦纹。
    # 用与手机相同的俯视外缘弧长计算两侧蓝纹。高模只多画极细的金边和晕染。
    import rice_spoon
    inner=(px>48)&(px<144)
    k=rice_spoon.border(.08*x,-.08*y,np.broadcast_to(inner,x.shape),noise)
    k+=.72*line(d,-.34,.035)+.6*line(d,-.44,.012)
    color=np.array([246.,243.,227.],dtype='f')
    albedo=color+(np.array([26,64,122],'f')-color)*g.clip(k*(.98+.065*noise))[...,None]
    gilt=line(d,.008,.021)*g.clip((y+3.12)*36)*g.clip((9.8-y)*29)
    albedo+=gilt[...,None]*(np.array([235,185,94],'f')-albedo)
    albedo+=noise[...,None]*1.7
    Image.fromarray(g.byte(albedo[::-1])).save(out/'pattern.png')
    Image.fromarray(g.byte(255*gilt[::-1])).save(out/'gilding.png')
    mural=wide_canal()
    mural.save(out/'river.png')
    print('atlas',out,mural.size,flush=True)


def track(shot):
    # 单独保留原拟音母线。室内音是原项目的瓷器实录，峡口环境由相同气泡与风场塑形。
    m=_Mix(DURATION,2201)
    _shore(m,6.2)
    room=m.bus.copy()
    _glaze(m,'bank')
    # 用盏里最后一个小水音接住船，不沿用旧版横摇时碰碗的声音。
    gain=np.interp(np.arange(len(m.bus))/RATE,[0,4.05,4.60,DURATION],
                   [1.,1.,0.,0.])[:,None]
    m.bus=room+(m.bus-room)*gain
    if shot=='A':
        m.water(4.01,.87,-17,.91,(.2,-.32),.26,420,foam=.08)
        m.china(4.69,-13,-.11,1.38,.24)
        m.air(4.28,1.64,-18,(165,2300),(.17,-.56),.50,6)
    else:
        m.air(3.51,2.36,-16,(132,1300),(-.63,.60),.61,4)
        m.water(3.70,1.23,-15,1.22,(.48,-.54),.42,foam=.19)
        m.air(4.97,.84,-19,(650,4100),(.52,-.53),.55,22)
        m.cut(RUB,5.38,-20,.74,.16)
        m.china(6.36,-16,-.47,1.38,.075)
    m.rng=np.random.default_rng(317)
    m.air(5.52,1.49,-21,(170,2350),(.6,-.02),.76,26)
    m.cut(RUB,6.59,-16,.48,(.27,.03))
    m.cut(BODY,LAND,-9,.65)
    m.cut(STICK,LAND+.024,-17,.76,.15)
    m.china(LAND+.035,-12,-.22,1.10,.16)
    m.cut(EDGE,7.034,-21,.85,-.23)
    m.air(7.07,.55,-22,(670,4100),(-.75,.32),.71,20)
    m.cut(KNOCK,7.55,-14,.78)
    m.cut(TIP,7.557,-19,.88)
    m.air(7.38,1.42,-24,(1160,5320),(-.11,.38),.28,7)
    for i,a0 in ((731,.087),(1507,.062),(2430,.05)):
        m.bus[i:]+=a0*m.bus[:-i,::-1]
    m.bus[-4800:]*=np.linspace(1,0,4800)[:,None]
    # 固定增益使共用段逐采样一致，并给 AAC 真峰值留余量。
    return (1.78*m.bus).astype(np.float32)


# 桥腹长度由河面和桥外显影共用。过拱后的视锥不再擦到最后一块券石。
ARCH = 3.43
CRADLE = round(FPS*LAND)


def canal(t):
    return g.canal(t, depth=ARCH)


def portal(t,ink):
    return _portal(t,ink,depth=ARCH)


def frame_source(shot, i):
    if shot not in BEGIN or not 0<=i<TOTAL:
        raise ValueError((shot,i))
    if i<BEGIN[shot]:
        return 'ink'
    # 两台摄影机、叶舟和焦点已在 F408 合到同一位置。
    return 'A' if i>=CRADLE else shot


def plate(t, studio):
    if t<2.50:
        return entrance(t,studio)
    im=canal(t)
    if t<BEGIN['B']/FPS-.005:
        g.wake(im,t)
        g.petal(im,t)
    return im


ARC=234


def mural_time(t):
    """河水靠近匙底时渐息，停在微距的第一张釉画上。"""
    u=max(0.,min(1.,(t-ARC/FPS)/.40))
    return t+.40*u*u*(1-u)


def settle(t,studio):
    return canal(mural_time(t))


def prepare(work, start=0, end=BEGIN['A'], *, river_only=False):
    folder=work/'ink'
    folder.mkdir(exist_ok=True,parents=True)
    studio=Studio()
    for i in range(start,end):
        if not river_only:
            im=exposure(plate,i/FPS,studio)
            validate_frame(im)
            im.save(folder/f'{i:04d}.png',compress_level=1)
        if i>=ARC:
            im=exposure(settle,i/FPS,studio)
            im.save(folder/f'river-{i:04d}.png',compress_level=1)
        if not i%30:
            print("ink",i,flush=True)


# 在同一曝光下取样的 AgX 釉色阶梯，以钴蓝原画明度索引。保留水光，压住高光。
_LEVELS=np.array([
    [14,22,22,23,19,21,27,40,56,78,97,115,131,146,160,171,181,191,199,207,213],
    [40,46,52,63,73,86,100,115,128,142,152,162,171,179,186,192,198,202,206,210,211],
    [66,81,93,110,131,148,162,172,181,188,192,195,197,199,200,202,203,205,205,207,204],
])
_PIGMENT=np.asarray([np.interp(np.arange(256),np.arange(8,256,12),row)
                      for row in _LEVELS],dtype='f').T


def ceramic(im,t):
    """结束水面透视时同时收光圈；只做色彩响应，保持单次取景。"""
    k=ease(t,3.94,4.30)
    if k<=0.:
        return im
    src=cv2.GaussianBlur(np.asarray(im),(0,0),max(.1,k*.76)).astype('f')
    shade=src.mean(2).astype('uint8')
    return Image.fromarray(g.byte(src+(_PIGMENT[shade]-src)*k))


def leaf_pose(t,shot):
    # 钴蓝的反光越过券石，末帧对准三维叶舟的质心和惯性方向。
    x,y,w,angle,spin=g.flight(t)
    k=ease(t,4.13,4.30)
    dx,dy,tilt,roll=(353,732,350,.48) if shot=='A' else (359,742,354,.58)
    w+=(87.-w)*k
    x+=(dx-x)*k
    y+=(dy-y)*k
    angle+=(tilt-angle)*k
    spin+=(roll-spin)*k
    return x,y,w,angle,spin,k


def print_leaf(im,t,shot):
    x,y,w,angle,spin,k=leaf_pose(t,shot)
    if k<1.:
        if k>0:
            reflection=im.copy()
            g.wake(reflection,t)
            im.paste(reflection,(0,0),Image.new('L',im.size,round(255*(1-k))))
        else:
            g.wake(im,t)
    g.draw_petal(im,x,y,w,angle,spin,relief=k,warm=.64 if shot=='A' else 0.)


def steam(im,shot,t):
    """从汤面上三个起点发出热气；托盘被推来时略向身后拖尾。"""
    a=ease(t,5.09,5.87)
    if not a:
        return
    camera=rig(shot,t)
    rim=mount(t,DISH)+[0,0,6.30]
    def project(p):
        return frame_point(camera,p)
    x,y=project(rim)
    span=abs(project(rim+[8.4,0,0])[0]-project(rim-[8.4,0,0])[0])
    if x>W+span*.4 or span<65:
        return
    # 近白蒸汽在窗光下才明显。薄雾用半幅云团，形状与菜品无关。
    size=(W//2,H//2)
    veil=np.zeros(size[::-1],'f')
    for j,route in enumerate(((-3.65,.25),(-.55,2.2),(2.7,1.22))):
        for step in range(25):
            f=step/24
            u=t*3.5+j*1.8-6.15*f
            p=rim+[route[0]+f*(.9+1.6*np.sin(u)+2.5*(1-ease(t,6.34,7.4))),
                   route[1]+1.6*f*np.cos(u*.73), .25+f*(8.8+1.75*np.cos(t*2+j))]
            px,py=project(p)/2
            r=max(1.1, span*.019*(.72+f*2.15))
            lo,hi=max(0,int(px-3*r)),min(size[0],int(px+3*r+1))
            top,end=max(0,int(py-3*r)),min(size[1],int(py+3*r+1))
            if hi<=lo or end<=top:
                continue
            puff=(np.arange(lo,hi)[None,:]-px)**2+(np.arange(top,end)[:,None]-py)**2
            veil[top:end,lo:hi]+=np.exp(-puff/(r*r))*np.sin(np.pi*f)**.8*(.64+.28*np.cos(2*u))
    v=Image.fromarray(g.byte(np.minimum(veil*a*9.,49.))).resize((W,H),Image.Resampling.BICUBIC)
    im.paste((252,247,229),(0,0,W,H),v)


def dress(im,shot,i,studio):
    t=i/FPS
    if i>=BEGIN['A']:
        steam(im,shot,t)
        studio._award(im,t-6.45)
    return im


def open_colour(image, ink, t):
    """桥后的格扇与柳树先是釉下青花，越过它们的水纹再带回本色。"""
    aperture=portal(t,ink)
    if t>=3.97:
        ink.paste(image,(0,0),aperture)
        return ink
    # 色彩沿桥孔后方的实际物体浮现。即使明暗跳到前景，显色也不能抢在建筑前面。
    rgb=np.asarray(image)
    lum=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype('f')
    line=lum-cv2.GaussianBlur(lum,(0,0),2.1)
    density=lum*1.09+line*1.04+5+g.wash()[0]*.36
    under=g.cobalt()[g.byte(density)]
    distance=cv2.distanceTransform((np.asarray(aperture)>120).astype('uint8'),cv2.DIST_L2,5)
    k=ease(t,3.47,3.97)
    pigment=g.clip((distance-10)/100.+1.11*k+line*.0021*(1.-k))
    pigment*=pigment*(3.-2.*pigment)
    value=under.astype('f')+(rgb.astype('f')-under)*pigment[...,None]
    ink.paste(Image.fromarray(g.byte(value)),(0,0),aperture)
    return ink


def frame(work,shot,i,studio):
    key=frame_source(shot,i)
    t=i/FPS
    if i<BEGIN['A']:
        prefix='river-' if shot=='A' and i>=ARC else ''
        with Image.open(work/'ink'/f'{prefix}{i:04d}.png') as source:
            ink=source.convert("RGB")
        if i<BEGIN['B']:
            return ink
    if key!='ink':
        with Image.open(work/'final'/f'{key}-{i:04d}.png') as source:
            im=source.convert("RGB")
        validate_frame(im)
        if i>=BEGIN['A']:
            return dress(im,shot,i,studio)
        ink=open_colour(im,ink,t)
    if shot=='A':
        ink=ceramic(ink,t)
    print_leaf(ink,t,shot)
    return ink


def score():
    """定稿的原始器乐录音，与 576 帧画面同长；不裁切或拉伸乐句。"""
    with wave.open(str(BASE.parents[2]/'art/audio/river-light.wav'),'rb') as wav:
        size=round(RATE*DURATION)
        if (wav.getframerate(),wav.getnchannels(),wav.getsampwidth(),wav.getnframes())!=(RATE,2,2,size):
            raise ValueError('午餐配乐需要等长 48 kHz、16 位双声道 PCM')
        return np.frombuffer(wav.readframes(size),'<i2').reshape(size,2).astype('f')/32768.


def mixdown(shot):
    fx=track(shot)
    if shot!='A':
        return fx
    return soundtrack(fx)['mix']


def soundtrack(fx):
    """手机可关闭任一母线；主混保留定稿的加法、淡出顺序和精度。"""
    # 笛子从釉面延续到实桌，瓷碰、归匙、漆盘停稳和落印时给近景拟音让位。
    # 每行是时间（秒）、器乐与拟音相对于各自母带的 dB。
    marks=np.array([
        [0,1.6,-4], [.57,1.6,-4], [.72,-2.,-1.5], [.82,-2.,-1.5],
        [1.18,1.8,-4.5], [3.48,1.5,-4.5], [3.92,1.5,-6.2],
        [4.42,2.,-5.4], [4.65,-1.,-1.7], [4.77,-1.,-1.7],
        [5.16,2.,-4.8], [6.48,2.7,-4.8], [6.81,-1.,-1.6], [6.94,-1.,-1.6],
        [7.25,2.7,-4.5], [7.51,-1.,-1.7], [7.60,-1.,-1.7], [7.94,3.,-4.5]
    ])
    t=np.arange(len(fx))/RATE
    def gain(db):
        return np.power(10.,np.interp(t,marks[:,0],db)/20).astype('f')[:,None]
    music=score()*gain(marks[:,1])
    effects=fx*gain(marks[:,2])
    stems={'music':music,'effects':effects,'mix':music+effects}
    for stem in stems.values():
        stem[-1440:]*=np.linspace(1,0,1440)[:,None]**2
    return stems


def finish(work,shot):
    studio=Studio()
    folder=work/'delivery'
    folder.mkdir(parents=True,exist_ok=True)
    cut=CUTS[shot]
    encode(shot,folder,cut,lambda i:frame(work,shot,i,studio))
    mux(shot,folder,cut,mixdown(shot))


def render(exe,script,params):
    """Blender 与视频编码进程各自持有内存，图库只接收最终核验的两支片。"""
    subprocess.run([exe,'-b','--factory-startup','--python-exit-code','1','--python',
                    str(BASE/script),'--',*map(str,params)],check=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path)
    p.add_argument('--step',choices=('all','prepare','film','model','finish','music'),default='all')
    p.add_argument('--blender',default=os.environ.get('BLENDER','blender'))
    p.add_argument('--samples',type=int,default=28)
    opts=p.parse_args()
    work=opts.work.resolve()
    if opts.step=='music':
        mux('A',work/'delivery',CUTS['A'],mixdown('A'))
        return
    atlas=work/'atlas'
    atlas.mkdir(parents=True,exist_ok=True)
    if opts.step in ('prepare','all'):
        ornaments(atlas)
        prepare(work)
    if opts.step in ('film','all'):
        for shot in CUTS:
            render(opts.blender,'film.py',
                   [shot,work/'final','--boat',atlas,'--samples',opts.samples,
                    '--stop',TOTAL if shot=='A' else CRADLE,'--check'])
    if opts.step in ('model','all'):
        from sheet import publish
        render(opts.blender,'study.py',[work/'study',atlas])
        publish(work/'study')
    if opts.step in ('finish','all'):
        for shot in CUTS:
            finish(work,shot)


if __name__=='__main__':
    main()
