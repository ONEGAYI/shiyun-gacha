"""午餐选片台。读取与安卓相同的 GLB、TR01 和题字；不在磁盘缓存单帧。"""
import math
import os
import struct
import sys
from functools import cached_property
from typing import NamedTuple
from pathlib import Path

import cv2
import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/art/porcelain'))
from check import unpack
from kiln import turn, tilt as pitch_matrix
sys.path.pop(0)

W, H = 540, 1200
GEN = ROOT / 'app/build/generated'
MARKET = GEN / 'shiyun/assets/stage/market'
RAD = np.pi / 180


def smooth(a, b, t):
    k = min(1., max(0., (t-a)/(b-a)))
    return k*k*(3.-2.*k)


@njit(cache=True)
def shade(vertices, faces, channels, tex, texture, out):
    # 同一光栅器分别支持首页釉下 UV 和食器层的顶点着色。
    h,w = out.shape[:2]
    zbuf = np.zeros((h,w), np.float32)
    for i,j,k in faces:
        x,y,z = vertices[i]
        x1,y1,z1 = vertices[j]
        x2,y2,z2 = vertices[k]
        a,b,c,d = x1-x,y1-y,x2-x,y2-y
        det = a*d-b*c
        if abs(det) < 1.e-6:
            continue
        for py in range(max(0,int(min(y,y1,y2))),min(h,int(max(y,y1,y2))+1)):
            for px in range(max(0,int(min(x,x1,x2))),min(w,int(max(x,x1,x2))+1)):
                v = ((px-x)*d-(py-y)*c)/det
                q = ((py-y)*a-(px-x)*b)/det
                u = 1.-v-q
                if min(u,v,q) < -.00001:
                    continue
                dep = z*u+z1*v+z2*q
                if dep <= zbuf[py,px]:
                    continue
                zbuf[py,px] = dep
                out[py,px,3] = 255
                f,g,h0 = z*u/dep,z1*v/dep,z2*q/dep
                if texture:
                    tx = (channels[i,0]*f+channels[j,0]*g+channels[k,0]*h0)*(tex.shape[1]-1)
                    ty = (channels[i,1]*f+channels[j,1]*g+channels[k,1]*h0)*(tex.shape[0]-1)
                    xx = min(tex.shape[1]-2,max(0,int(tx)))
                    yy = min(tex.shape[0]-2,max(0,int(ty)))
                    dx,dy = tx-xx,ty-yy
                    for l in range(3):
                        val = ((tex[yy,xx,l]*(1-dx)+tex[yy,xx+1,l]*dx)*(1-dy)
                                 +(tex[yy+1,xx,l]*(1-dx)+tex[yy+1,xx+1,l]*dx)*dy)
                        out[py,px,l] = min(255,max(0,val))
                else:
                    for l in range(3):
                        out[py,px,l] = min(255,max(0,channels[i,l]*f+channels[j,l]*g+channels[k,l]*h0))


def model(path, start=0, end=None):
    v,uv,tri,tex = unpack(path)
    rgb = np.asarray(tex).astype(np.float32)
    rgb = np.clip((rgb-85.)*[1.075,1.02,.96]+[91,86,79],0,255).astype(np.uint8)
    return island((v.astype(float),tri.astype(np.int32),uv.copy(),rgb),start,end)


def island(mesh,start=0,end=None):
    v,tri,uv,rgb = mesh
    end = end if end is not None else len(v)
    keep = (tri.min(1)>=start)&(tri.max(1)<end)
    return v[start:end], tri[keep]-start, uv[start:end], rgb


def wonton():
    b = (GEN/'feast-trays/assets/feast/mesh/wontons.tray').read_bytes()
    flag,n,m,png = struct.unpack_from('<4siii',b)
    assert flag == b'TR01' and png == 0
    v = np.frombuffer(b,'<f4',n*14,16).reshape(-1,14).astype(float)
    f = np.frombuffer(b,'<i4',m,16+n*56).reshape(-1,3)
    return v[:,:3], f, v[:,3:],None


def light(inputs,rot):
    n = inputs[:,:3] @ rot
    l = np.array([.56,.80,.20])
    key = np.clip(n@l,0,1)
    spec = np.clip(n@np.array([.36,.49,.79]),0,1)**35
    ao = np.clip(inputs[:,7], .25, 1.)
    fill = np.array([.64,.69,.73])+(key[:,None]*[.52,.43,.29])
    rgb = inputs[:,3:6]*fill*(.35+.65*ao[:,None]) + spec[:,None]*[.39,.30,.21]
    return (rgb*255).astype(np.float32)


def project(image, mesh, points, colors, x, y, scale, angle=0., distance=4.6):
    depth = distance/(distance-points[:,2])
    xy = points[:,:2]*depth[:,None]*[scale,-scale]
    a = angle*RAD
    xy = xy @ np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])
    xy += [x,y]
    left,top = np.maximum(0,np.floor(xy.min(0)-1)).astype(int)
    right,bottom = np.minimum([W,H],np.ceil(xy.max(0)+2)).astype(int)
    if right<=left or bottom<=top:
        return
    aa = 2 if (right-left)*(bottom-top) < 385000 else 1
    v = np.column_stack(((xy-[left,top])*aa,depth)).astype(np.float32)
    out = np.zeros(((bottom-top)*aa,(right-left)*aa,4),np.uint8)
    tex = mesh[3]
    shade(v,mesh[1],colors,tex if tex is not None else np.zeros((1,1,3),np.uint8),tex is not None,out)
    patch = Image.fromarray(out)
    if aa>1:
        patch = patch.resize((int(right-left),int(bottom-top)),Image.Resampling.BOX)
    image.paste(patch,(int(left),int(top)),patch)


def pool_shadow(im,x,y,rx,ry,lift=0.):
    if rx<=1 or ry<=.2 or rx>W*3:return
    layer = Image.new("L",(156,88))
    d = ImageDraw.Draw(layer)
    d.ellipse((11,20,133,75),fill=125)
    d.ellipse((30,27,135,66),fill=205)
    layer = layer.filter(ImageFilter.GaussianBlur(5+min(14,max(lift,0)/7)))
    if lift>0:
        layer=layer.point(lambda v:v*math.exp(-lift/150))
    size=(int(2.7*rx),max(1,int(3.4*ry)))
    layer=layer.resize(size, Image.Resampling.BILINEAR)
    px=int(x-rx*1.51-lift*.22)
    py=int(y-ry*1.66+lift)
    im.paste((12,29,31),(px,py,px+size[0],py+size[1]),layer)


def spark(im,x,y,s,alpha):
    d=ImageDraw.Draw(im,"RGBA")
    gold=(255,214,105,round(225*alpha))
    for a in [0,math.pi*.25]:
        xy=[]
        for i in range(8):
            ang=i*math.pi/4+a
            r=s*(1 if i%2==0 else .2)*(1 if a==0 else .58)
            xy.append((x+r*math.cos(ang),y+r*math.sin(ang)))
        d.polygon(xy,fill=gold)
    d.ellipse((x-.14*s,y-.14*s,x+.14*s,y+.14*s),fill=(255,255,240,int(alpha*255)))


class Placement(NamedTuple):
    x: float
    y: float
    width: float
    lift: float
    pitch: float
    yaw: float
    roll: float


def lunch_meshes(vertex_count):
    # kiln 按图集岛高度排序。中间只含汤匙；柄长、圈数改变不截断，也不把花瓣带进来。
    chopsticks = 2*8*17
    petals = 2*8*15
    return chopsticks, vertex_count-petals


class Studio:
    # 手机只借开场的碗、柳岸、桌面和瓷匙。离线样片画到端菜时才取固定菜和题字。
    @cached_property
    def food(self):
        return wonton()

    @cached_property
    def sign(self):
        return Image.open(GEN/'feast-signs/assets/feast/ink/wontons.png').convert('RGBA')

    def __init__(self, *, market=None, worktop=None):
        market = market or MARKET
        self.noon=model(market/'noon.glb')
        props=model(market/'atlunch.glb')
        cut,stop=lunch_meshes(len(props[0]))
        self.scoop=island(props,cut,stop)
        self.chop=island(props,0,cut)
        self.willow=Image.open(market/'willow.webp').convert('RGB')
        self.paint=Image.open(worktop or GEN/'feast-table/assets/feast/lacquer.jpg').convert('RGB')
        self.light=self._light()
        sy,sx=np.indices((440,480),dtype=np.float32)
        soft=np.sin(np.pi*sx/480)**2*np.sin(np.pi*sy/440)**2
        light=(np.cos((sx+.76*sy)*.132)+1.)*29+14
        self.shine=Image.new('RGBA',(480,440),(255,222,150,0))
        self.shine.putalpha(Image.fromarray(np.uint8(soft*light)).filter(ImageFilter.GaussianBlur(4)))
        # 折射、散景随绝对时间变化，不依赖上一个渲染帧。
        self.x,self.y=np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32))
        self.bg=np.array(self.willow.resize((1010,1010),Image.Resampling.LANCZOS))
        self.grain=ImageOps.fit(self.paint,(750,1560),method=Image.Resampling.LANCZOS)
        self.rng=np.random.default_rng(31).random((84,4))

    @staticmethod
    def _light():
        y,x=np.indices((300,135),dtype=np.float32)
        l=np.exp(-((x-101)/63)**2-((y-50)/96)**2)
        return Image.fromarray(np.uint8(np.clip(l*64,0,255))).resize((W,H))

    def horizon(self,t,pan=0.,tilt=0.,zoom=1.):
        x=(self.x-270-pan)/max(.3,zoom)+505
        y=(self.y-600-tilt)/max(.3,zoom)+490
        k=np.clip((y-493)/180,0,1)
        dy=np.sin(y*.16+2.0*t+np.sin(.042*x+2*t))*k*2.4
        out=cv2.remap(self.bg,x,y+dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
        im=Image.fromarray(out)
        im.paste((255,229,167),(0,0,W,H),self.light)
        return im

    def bowl(self,im,x,y,width,pitch=24.,yaw=0.,roll=0.,lift=0.):
        if width<1:return
        scale=width*.48
        points=(self.noon[0]-[0,.49,0])@turn(yaw*RAD)@pitch_matrix(pitch*RAD)
        floor=scale*.49*math.cos(pitch*RAD)
        pool_shadow(im,x,y+floor,width*.34,width*.081,lift)
        project(im,self.noon,points,self.noon[2],x,y,scale,roll,5.65)

    def spoon(self,im,x,y,length=180.,angle=-55.,pitch=42.,roll=0.,lift=0.):
        if length<1:return
        p=(self.scoop[0]-[.73,.064,1.03])@turn(.626)
        p=p@np.array([[np.cos(roll*RAD),np.sin(roll*RAD),0],
                      [-np.sin(roll*RAD),np.cos(roll*RAD),0],[0,0,1.]])@pitch_matrix(pitch*RAD)
        scale=length/(.74*math.sin(max(16.,pitch)*RAD)+.34)
        dx,dy=length*.36*math.cos(angle*RAD),length*.36*math.sin(angle*RAD)
        shadow=Image.new("L",(W//3,H//3))
        draw=ImageDraw.Draw(shadow)
        draw.line([(int(x/3),int((y+lift+10)/3)),(int((x+dx*1.9)/3),int((y+dy*1.9+lift+12)/3))],
                  fill=125,width=max(1,int(length*.066)))
        shadow=shadow.filter(ImageFilter.GaussianBlur(3+min(12,abs(lift)*.04))).resize((W,H))
        im.paste((21,28,25),(0,0,W,H),shadow)
        pool_shadow(im,x,y+length*.063,length*.18,length*.106,lift)
        project(im,self.scoop,p,self.scoop[2],x,y,scale,angle+90.,4.1)

    def _table(self,im,t,edge,pan,zoom,tilt,*,sweep=False):
        # 远岸被桌沿实际截去。斜窗光反射随物方摇移，纹理与近层有独立视差。
        if edge>=H:return
        iw,ih=self.grain.size
        origin=(375-(270+pan)/zoom,870-(700+tilt)/zoom)
        if sweep:
            # 用实际足圈的落点反投漆纹；长桌横移中绝不能露出纯色补边。
            dy = (self.y-edge)/zoom
            width = .87+.00033*dy
            sx = 375 + ((self.x-270)/width - pan)/zoom
            sy = 137+dy*1.08
            tray = Image.fromarray(cv2.remap(np.asarray(self.grain),sx,sy,cv2.INTER_LINEAR,
                                              borderMode=cv2.BORDER_REFLECT_101))
        else:
            tray=self.grain.transform((W,H),Image.Transform.AFFINE,
                   (1/zoom,0,origin[0],0,1/zoom,origin[1]),resample=Image.Resampling.BILINEAR,fillcolor=(29,64,63))
        tray=Image.blend(tray,Image.new('RGB',(W,H),(19,92,90)),.23)
        if edge>0:
            # 远岸投在漆面。越靠近镜头，水光越分散、越暗。
            reflection=cv2.flip(np.asarray(im)[:int(edge)],0)
            if reflection.size:
                rows=min(H-int(edge),reflection.shape[0])
                dx=self.x[:rows]; dy=self.y[:rows]
                sx=dx+1.5*np.sin(dy*.06+t)*np.sin(dx*.04+t)
                sy=dy*.82+np.sin(dx*.055+dy*.083+t*2)*np.cos(dy*.17+t)*6
                refl=cv2.remap(reflection,sx,sy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
                wt=Image.fromarray(np.uint8((.42+.11*np.sin(dx*.012-dy*.023))*180*np.exp(-dy/187)))
                tray.paste(Image.fromarray(refl),(0,int(edge)),wt)
        sheen=self.shine
        tray.paste(sheen,(int(135+.26*pan+15*math.cos(t*.78)),int(edge-34+10*math.sin(t*.52))),sheen)
        if sweep:
            for offset in (-1180,-590,0,590):
                x = int(-85+.89*pan+offset)
                tray.paste(sheen,(x,int(edge+64)),sheen)
        d=ImageDraw.Draw(tray,'RGBA')
        for i,(u,v,z,s) in enumerate(self.rng):
            xx=270+pan*.8+(u-.5)*W*zoom
            yy=edge+v*max(800,H-edge)
            k=max(0,math.sin(t*(.5+s)+z*37))**8
            if k>.05:
                d.ellipse((xx-2,yy-1,xx+2,yy+1),fill=(255,220,141,int(108*k)))
        for level in (0,3,6):
            d.arc((-1070,edge+level,1610,edge+level+2200),250,290,fill=(234,184,110,45),width=1)
        top=max(0,int(edge))
        if top<H:im.paste(tray.crop((0,top,W,H)),(0,top))
        if edge>0:
            d=ImageDraw.Draw(im)
            for k,(col,th) in enumerate([('#563521',13),('#ad6c39',8),('#ffc584',2)]):
                d.line((0,edge+4-2*k,W,edge+4-2*k),fill=col,width=th)
            im.paste(im.filter(ImageFilter.GaussianBlur(3)).crop((0,0,W,min(H,int(edge+18)))),(0,0))

    def base(self,t,*,pan=0.,tilt=0.,zoom=1.,bowl=True,spoon=True,props=True,blur=0.):
        zoom=max(.3,zoom)
        im=self.horizon(t,pan*.26,tilt*.32-315,1.+(zoom-1)*.29)
        im=im.filter(ImageFilter.GaussianBlur(3.1+min(4,abs(zoom-1)*2)))
        edge=700+tilt*.82-151*zoom
        self._table(im,t,min(1199.,edge),pan,zoom,tilt)
        cx,cy=270+pan,700+tilt
        if props:
            sticks=(self.chop[0]+[0,0,-1.456])@pitch_matrix(43*RAD)
            project(im,self.chop,sticks,self.chop[2],cx-4*zoom,cy+316*zoom,237*zoom,0.,5.2)
            d=ImageDraw.Draw(im,'RGBA')
            for i,(a,b) in enumerate([(36,199),(63,213)]):
                x,y=cx+zoom*a,cy+zoom*b
                d.polygon([(x-9*zoom,y),(x-5*zoom,y-8*zoom),(x+10*zoom,y-3*zoom),(x,y+4*zoom)],
                          fill=(247,180+26*i,82,238))
        if bowl:
            self.bowl(im,cx,cy,385*zoom,pitch=max(4.,min(75.,24.-tilt*.021)),yaw=-pan*.019)
        if spoon:
            self.spoon(im,cx+147*zoom,cy+210*zoom,length=180*zoom)
        if blur>0:
            im=im.filter(ImageFilter.GaussianBlur(blur))
        return im

    def _steam(self,im,x,y,width,t,strength):
        v=Image.new('L',(270,600))
        dc=ImageDraw.Draw(v)
        for j in range(5):
            pts=[]
            for k in range(35):
                u=k/35
                xx=x+width*((j-2)*.09+.038*math.sin(u*6+t*3+j*1.54)+.09*u)
                yy=y-u*width*.45+10*math.sin(2*t+j)
                pts.append((xx*.5,yy*.5))
            dc.line(pts,fill=int(65*strength),width=5+j)
        v=v.filter(ImageFilter.GaussianBlur(7)).resize((W,H))
        im.paste((251,252,232),(0,0,W,H),v)

    def _salon(self):
        """临水茶亭的内墙。卷轴、竹隔和洞开的庭窗占据不同的横向位置。"""
        h, w = 1100, 1500
        y, x = np.mgrid[:h,:w].astype('f')
        tone = (np.exp(-((x-511)/430)**2)*.31+.62
                +.085*np.sin(x*.023+y*.019) + .044*np.sin(x*.134+y*.109))
        paint = np.array([239,207,151])*tone[...,None]
        screen = Image.fromarray(paint.astype('uint8')).convert('RGBA')
        d = ImageDraw.Draw(screen)
        # 把饭桌放在临水廊檐下，厅内只挂一卷画，窗外是另一进亮院。
        d.rectangle((0,799,w,h),fill='#4a2d25')
        for a in range(0,w,132):
            d.rectangle((a+9,818,a+126,1088),fill='#633a26',outline='#ad7543',width=4)
        d.rectangle((134,192,443,740),fill='#4c3a32')
        d.rectangle((143,197,434,727),fill='#aa925b')
        d.rectangle((156,223,420,705),fill='#e0c88f')
        panel = ImageOps.fit(self.willow.convert('L'), (246,399), centering=(.72,.45))
        ink = ImageOps.colorize(panel, '#293930','#ead29e')
        screen.paste(ink, (166,262))
        d.rectangle((360,600,382,634),fill='#933a22')
        for a in (184,727,784):
            d.rectangle((105,a,473,a+13),fill='#432520')
            d.rectangle((106,a+2,472,a+5),fill='#cf9757')
        d.rectangle((541,0,w,788), fill=(0,0,0,0))
        for a in (0,96,773,792):
            d.rectangle((0,a,w,a+22),fill='#3a211b')
            d.rectangle((0,a+1,w,a+6),fill='#955730')
        for a in (16, 490, 1032, 1426):
            d.rectangle((a,0,a+70,h),fill='#4c241b')
            d.rectangle((a+4,0,a+12,h),fill='#ad6837')
            d.rectangle((a+51,0,a+63,h),fill='#351a12')
        for a in (558,1100):
            for j in range(8):
                left=a+j*60
                d.line((left,5,left,195),fill='#502a1b',width=9)
                d.line((left,76,left+30,108,left+60,76,left+30,45,left,76),fill='#673521',width=8)
            d.rectangle((a,172,a+480,203),fill='#613420')
        return screen

    @staticmethod
    def serve_pose(t):
        """横向是摄影机扫向右侧餐位，只有最末一小段是食器悬空、压下和回弹。"""
        d = max(0., 6.43-t)
        settle = max(0., t-6.43)
        rebound = math.sin(34*settle)*math.exp(-13*settle)
        drift = math.sin(17*settle)*math.exp(-9*settle)
        approach = smooth(5.43, 6.48, t)
        rise = smooth(6.72, 8.4, t)
        x = 270+555*d**1.53-16*drift+14*math.sin(rise*math.pi)
        y = 777+65*approach-76*rise
        lift = 52*(1.-max(0.,1-d/.41)**2.25)+12*max(0.,rebound)
        width = 373+53*approach+29*math.sin(rise*math.pi)-42*rise
        pitch = 18+12*approach+13*rise-3.3*rebound
        return Placement(x, y, width, lift, pitch, 22-16*approach-9*rise-5*drift,
                         -3.5*(1-approach)+2.2*rebound)

    def lunch_table(self, t):
        """桌上的新餐、餐具和漆纹共用一个横向轨道，远墙的视差更小。"""
        if not hasattr(self, '_inner_wall'):
            self._inner_wall = self._salon()
        p = self.serve_pose(t)
        rise = smooth(6.72,8.4,t)
        travel = smooth(4.15,6.65,t)
        j = max(0., t-6.43)
        shake = 6*math.sin(j*34)*math.exp(-j*13)
        edge = 548+160*(1.-smooth(4.30,4.90,t))-362*smooth(5.30,6.62,t)-145*rise+shake
        pan = p.x-270
        zoom = p.width/370
        im = self.horizon(t, pan=106-193*travel, tilt=-204-171*travel-79*rise, zoom=1.50)
        x = round(75+655*travel+69*rise)
        h = round(79+236*travel+175*rise)
        part = self._inner_wall.crop((x,h,x+W,h+H))
        im.paste(part,(0,0),part)
        im = im.filter(ImageFilter.GaussianBlur(5+2*travel))
        self._table(im,t,edge,pan,zoom,(edge+151*zoom-700)/.82, sweep=True)
        # 筷子靠左，汤匙压右前景，早于碗足到达；镜头升起时扫过它们。
        if pan < 915:
            sticks = (self.chop[0]+[0,0,-1.456])@pitch_matrix((38+10*rise)*RAD)
            px, py = p.x-29*zoom, p.y+200*zoom-52*rise
            project(im, self.chop, sticks, self.chop[2], px, py, 227*zoom, -7.,5.2)
            self.spoon(im, p.x+140*zoom, p.y+181*zoom-36*rise,
                       length=171*zoom, angle=-41., pitch=36+9*rise)
        if t >= 5.45:
            self.serve(im,t)
        return im

    def _on_lacquer(self, im, pose, rot, colors):
        """桌面以足圈为镜面，碗朝下反射；相离越远反射越散。"""
        p = pose
        mirror = self.food[0].copy()
        mirror[:,1] = -mirror[:,1]
        reflected = Image.new('RGBA', im.size)
        project(reflected, self.food, mirror@rot, colors, p.x, p.y+p.lift, p.width, -p.roll, 3.55)
        # 漆纹吃掉了清晰的轮廓，仍能在落桌前看见器物的动势。
        blurred = reflected.filter(ImageFilter.GaussianBlur(4+p.lift*.047))
        alpha = np.asarray(blurred.getchannel('A'), dtype='f')
        fade = np.clip(1.-np.maximum(0., self.y-p.y)/(.58*p.width), 0., 1.)
        power = .30*math.exp(-p.lift/123.)
        im.paste(blurred, (0,0), Image.fromarray((power*alpha*fade**1.3).astype('uint8')))
        pool_shadow(im, p.x-8, p.y-p.lift, p.width*.38, p.width*.13, p.lift)
        pool_shadow(im, p.x, p.y-p.lift, p.width*.215, p.width*.098, p.lift*1.6)

    def serve(self, im, t):
        p = self.serve_pose(t)
        if p.x-.58*p.width > W:
            return
        # 先看见落在桌上的软影，再看见足圈靠近自己的影子。
        rot = turn(p.yaw*RAD)@pitch_matrix(p.pitch*RAD)
        vertices = self.food[0]@rot
        attributes = self.food[2]
        colors = light(attributes, rot)
        n = attributes[:, :3] @ rot
        # 斜窗的暖光掠过汤汁和白瓷：高光跟着法线而非跟着屏幕。
        flash = np.maximum(0., n @ np.array([.40,.40,.822]))**54
        band = np.clip(1.-abs(n[:,0]+.28)*10.,0.,1.)
        edge = np.maximum(0., 1.-n[:,2])**3
        colors += flash[:,None]*[38,32,22] + (band*edge)[:,None]*[10,17,21]
        colors = np.clip(colors*[1.045,1.019,.996]+[4,2,1],0,255).astype(np.float32)
        # 保留食物本色，瓷质区域有来自江面的冷反光和灶前窗格的暖光。
        shell = (abs(attributes[:,6]-.245)<.001) & (attributes[:,1]<.2)
        side = n[shell,0]
        porcelain = colors[shell].astype(float)
        edge_light = np.exp(-((side+.79)/.17)**2)
        softbox = np.exp(-((side-.44)/.34)**2)
        sky = np.clip(.5+n[shell,1]*.51, 0., 1.)
        wall_tint = .68+.21*side+.48*sky+.14*edge_light+.18*softbox
        porcelain = porcelain*wall_tint[:,None]+(1.-sky[:,None])*[0,17,24]
        porcelain += (softbox*sky)[:,None]*[35,23,11]
        colors[shell] = np.clip(porcelain,0.,255.)
        self._on_lacquer(im, p, rot, colors)
        project(im, self.food, vertices, colors, p.x, p.y-p.lift, p.width, p.roll, 3.55)
        self._steam(im,p.x,p.y-p.lift-p.width*.32,p.width,t,.76+.93*smooth(5.84,6.6,t))
        self._award(im, t-5.85)

    def final(self,s):
        # 摄影机先接落盘冲击，随后视线升高；食器的投影支点始终是碗底。
        t=max(0.,s)
        k=smooth(.68,2.06,t)
        im=self.base(3+t,bowl=False,spoon=False,props=False,tilt=-302-320*k,zoom=1.48+.58*k)
        j=max(0.,t-.58)
        jolt=math.sin(j*34)*math.exp(-j*10)
        lift=98*(1-smooth(.05,.58,t))+18*abs(jolt)+58*math.sin(k*math.pi)
        y=788-60*k-lift+11*jolt
        x=270+32*math.sin(k*math.pi)+4*jolt
        width=427-93*k+35*math.sin(k*math.pi)
        pitch=29+16*k-7*math.sin(k*math.pi)-4*jolt
        rot=turn((10*(1-k)-7)*RAD)@pitch_matrix(pitch*RAD)
        pt=self.food[0]@rot
        pool_shadow(im,x,y,width*.31,width*.087,lift)
        if t>.58 and t<1.36:
            d=ImageDraw.Draw(im,'RGBA')
            r=width*(.31+.36*smooth(.58,1.36,t))
            d.ellipse((x-r,y-r*.5,x+r,y+r*.5),outline=(253,193,104,int(183*(1-smooth(.64,1.36,t)))),width=2)
        project(im,self.food,pt,light(self.food[2],rot),x,y,width,-3*(1-k)+2*jolt,3.55)
        self._steam(im,x,y-.32*width,width,t,smooth(.32,.76,t))
        d=ImageDraw.Draw(im,'RGBA')
        for i,(u,v,z,phase) in enumerate(self.rng[:52]):
            px=25+u*490+9*math.cos(t+phase*18)
            py=975-(v*790+43*s)%790
            a=max(0.,math.sin(phase*15+s*3))*smooth(.25,.68,s)
            if a>0:
                d.ellipse((px-1,py-1,px+1+z,py+1+z),fill=(255,228,147,int(132*a)))
        self._award(im, t)
        return im

    def _award(self, im, t):
        mark=smooth(.76,1.10,t)
        if mark>0:
            d=ImageDraw.Draw(im,'RGBA')
            xc=135+270*mark
            for b in range(25):
                x0=109+(b-9)**2*.17+7*math.sin(b*72)
                x1=xc+19*math.sin(.13*b)-12+4*math.cos(b*3)
                yy=280+.98*b
                d.line((x0,yy,240,yy-22,x1,yy-37*mark),fill=(165+3*b,36+int(8*math.sin(b)),16,190),width=3)
            d.arc((100,230,430,336),208,318,fill=(255,192,86,184),width=1)
            for i in range(5):
                f=smooth(.83+i*.073,1.02+i*.073,t)
                if f>0:spark(im,173+49*i,284-6*i,(13+6*(i==2))*f,f)
            a=smooth(.92,1.4,t)
            if a>0:
                ink=self.sign
                tw=307
                th=int(tw*ink.height/ink.width)
                mask=ink.getchannel('A').resize((tw,th),Image.Resampling.LANCZOS)
                mask=mask.point(lambda v:v*a)
                top=round(330+(1-a)*18)
                im.paste((32,31,20),(118,top+4,118+tw,top+th+4),mask)
                im.paste((255,238,190),(116,top,116+tw,top+th),mask)
