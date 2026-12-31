"""把拆开的 V12 笼体、盖、碟、蛋与食签导出为各一张图集的静态网格。"""
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from check import BUILD, STAGE, mesh

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pack'))
from shape_glb import write_shape
from template_shapes import PI, bell, egg, ink, plate, quads, rgb, spin

CACHE = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'players'
OUT = STAGE / "acting"

def save(name, image, *parts):
    write_shape(OUT / (name + ".glb"), image, *parts)


def bamboo(stage, local):
    xyz, uv, f, atlas = mesh(stage / "assets.glb")
    tris = xyz[f]
    # 同一高度切开；原导出器压在篾条背后的遮光圆片由实物底面取代。
    body = tris[:, :, 1].min(1) < .9239
    plug = np.all(np.abs(tris[:, :, 1] - .977) < .0001, axis=1)
    assert body.sum() == 9432 and plug.sum() == 120
    cover = ~(body | plug)
    for shell in (True, False):
        name, key = ("shell", "empty") if shell else ("lid", "underside")
        side = Image.open(CACHE / (key + ".png")).convert("RGBA")
        patch = Image.new("RGB", side.size, (152, 93, 55))
        if not shell:
            # 梁脚原孔及交织缝在正交烘焙里是透明的；薄衬取周围竹篾的平均色。
            coarse = side.resize((32, 32), Image.Resampling.BOX)
            backing = coarse.resize(side.size, Image.Resampling.BILINEAR)
            patch.paste(backing, mask=backing.getchannel("A"))
        patch.paste(side, mask=side.getchannel("A"))
        patch = rgb(np.asarray(patch, float) * (.986, 1.027, 1.025) + (1, 4, 16))
        k = body if shell else cover
        # 保留原合盖正面的像素定位；笼身无须再占一整块盖顶贴图。
        crop = 1216 if shell else 0
        offset = atlas.height - crop
        tex = Image.new("RGB", (atlas.width, offset + patch.height), (152, 93, 55))
        tex.paste(atlas.crop((0, crop, 2048, 2048)))
        tex.paste(patch, (0, offset))
        original = (tris[k], uv[f[k]]*2048 - (0, crop))
        inner = local["tray" if shell else "weave"]
        if shell:
            profile = [(.993,.924), (.988,.929), (.976,.931), (.962,.930), (.949,.923),
                       (.944,.913), (.94,.899), (.94,.805), (.922,.79)]
        else:
            # 提梁插入篾面而不穿出盖背。只改动作模型，保留合盖图集及原提梁顶点。
            p, st = original
            feet = (st[:, :, 0] > 1664) & (st[:, :, 1] < 1248)
            p[:, :, 1][feet] = np.maximum(p[:, :, 1][feet], 1.089)
            # 止口插入内径 .94 的笼口。弧形薄衬位于两层竹篾之间，堵住交织处的针孔。
            profile = [(.993,.924), (.986,.932), (.977,.939), (.93,.945), (.911,.945),
                       (.910,.851), (.907,.848), (.901,.848), (.898,.851), (.898,.954),
                       (.892,.953), (.882,.959), (.882,.977)]
            profile += [(r, 1.085-.105*r*r) for r in np.linspace(.882, 0, 13)]
        # 共用 120 段和 -π/6 相位，以免开口接缝漏光。
        rim = quads(spin(profile, start=-PI/6))
        width = 2.08 if shell else 2.10

        def inside(p):
            return p, p[:, :, (0, 2)] * (1, 1 if shell else -1) * (patch.width/width) + (
                patch.width/2, offset + patch.height/2)

        save(name, tex, original, inside(rim), inside(inner))


def emblem():
    # 食签正反面共用錾刻：米粒、升腾的三缕热气和如意线。签面不排文字。
    w, h = 512, 1280
    y, x = np.mgrid[0:h, 0:w].astype("f")
    rng = np.random.default_rng(512)
    light = 1.00 + .15*np.sin(.012*y+.021*x) + .09*np.sin(.024*y-.004*x)
    light += rng.normal(0,.017,y.shape) + .013*np.sin(.56*x+.005*y)
    light += .28*bell(x+.41*y-440,63) - .24*bell(x+.41*y-612,89)
    # 朱漆签身，斜切的金地与金边。保留金属渐变给轮廓、米粒与錾纹。
    gold = (184,93,23) + (55,86,48) * light[...,None]**2
    lacquer = (107,14,12) + (59,20,9) * light[...,None]**2
    inset = np.minimum.reduce((x, w-x, y, h-y, (np.minimum(x,w-x)+np.minimum(y,h-y)-100)*.707))
    plate = ink(lacquer, (22-inset)*.4, gold)
    stroke = Image.new("L", (w,h))
    draw = ImageDraw.Draw(stroke)
    for pad in (27, 48):
        s = 122
        draw.line([(s,pad),(w-s,pad),(w-pad,s),(w-pad,h-s),(w-s,h-pad),
                   (s,h-pad),(pad,h-s),(pad,s),(s,pad)],fill=255,width=9 if pad==27 else 5,joint="curve")
    for cy in (148, 1132):
        draw.ellipse((226,cy-30,286,cy+30), outline=255, width=13)
        for dx in (-1, 1):
            draw.line([(256+dx*55,cy), (256+dx*94,cy-13), (256+dx*107,cy),
                       (256+dx*94,cy+13),(256+dx*55,cy)],fill=255,width=8)
    draw.ellipse((72,382,440,898),outline=255,width=9)
    draw.ellipse((84,394,428,886),outline=127,width=3)
    draw.pieslice((118,531,394,787), 0, 180,fill=255)
    draw.rounded_rectangle((105,637,407,665),radius=14,fill=255)
    draw.rounded_rectangle((190,790,322,815),radius=8,fill=255)
    draw.arc((135,567,377,711), 15,165,fill=0,width=8)
    for dx in (-68, 0, 68):
        start = 451 if not dx else 491
        draw.line([(256+dx+12*np.sin(.053*dy),dy) for dy in range(start,579)],fill=255,width=16)
    for dx in range(-3,4):
        cy = 596+abs(dx)*8
        draw.ellipse((241+dx*35,cy,271+dx*35,cy+24),fill=255)
    for cy in (305,975):
        draw.polygon([(256,cy-46),(269,cy-10),(305,cy),(269,cy+10),
                      (256,cy+46),(243,cy+10),(207,cy),(243,cy-10)],fill=255)
    mask = np.asarray(stroke.filter(ImageFilter.GaussianBlur(3)), float)/255
    plate = ink(plate, mask, gold+(8,12,14))
    plate += np.clip(np.gradient(mask, axis=0)+.42*np.gradient(mask,axis=1),-.15,.15)[...,None]*570
    tex = Image.new("RGB", (1024,h))
    tex.paste(rgb(plate))
    for i, (base, hot) in enumerate([((133,60,14),(255,219,112)),
                                     ((110,9,8),(246,48,20)), ((105,44,9),(255,240,160))]):
        t = np.linspace(0, 2*PI, 160)
        shine = (.48 + .4*np.sin(t)+.25*np.sin(t*3))[:,None]
        ramp = base + (np.array(hot)-base)*shine
        bands = ramp[None] + (10*np.cos(.042*y[:,:160])+rng.normal(0,4,(h,160)))[...,None]
        tex.paste(rgb(bands), (512+164*i,0))
    return tex


def token():
    def edge(dx,dy,z):
        x, y = .105-dx, .26-dy
        p = np.array([[x-.039,y],[x,y-.039],[x,-y+.039],[x-.039,-y],
                      [-x+.039,-y],[-x,-y+.039],[-x,y-.039],[-x+.039,y],[x-.039,y]])
        return np.c_[p, np.full(9,z)]

    sides = np.array([edge(.007,.007,-.021),edge(0,0,-.012),edge(0,0,.012),edge(.007,.007,.021)])
    parts = []
    for face in sides[[0,-1]]:
        p = np.stack((face[:-1], face[1:], np.tile(face.mean(0)*[0,0,1],(8,1))), 1)
        parts.append((p,(p[:,:,(0,1)]*(1/.196,-1/.506)+.5)*(512,1280)))
    uv = np.stack(np.meshgrid([556,623,531,552], np.linspace(10,1270,9), indexing="ij"), -1)
    parts.append((quads(sides), quads(uv)))

    def cord(points, radii, gold=False, n=10):
        t = np.linspace(0, 2*PI, n+1)
        p = np.asarray(points)
        flow = np.gradient(p, axis=0)
        flow /= np.linalg.norm(flow, axis=-1, keepdims=True)
        u = np.cross(flow, [0,0,1])
        u /= np.linalg.norm(u, axis=-1,keepdims=True)
        v = np.cross(flow,u)
        ring = u[:,None]*np.sin(t)[:,None] + v[:,None]*np.cos(t)[:,None]
        g = p[:,None] + np.broadcast_to(radii,(len(points),))[:,None,None]*ring
        s = 848 if gold else 684
        uv = np.stack(np.meshgrid(np.linspace(s, s+145, n+1),np.linspace(4,1276,len(p))), -1)
        parts.append((quads(g), quads(uv)))

    # 红绳从右上穿孔绕出，斜坠一束分丝流苏。
    t = np.linspace(0,2*PI,33)
    cord(np.stack((.016*np.cos(t),.201+.016*np.sin(t),t*0+.024),-1), .005, True)
    t = np.linspace(0,1,29)
    for side in (0,1):
        cord(np.stack((.169*t, .201+.075*np.sin(t*PI)-.128*t+side*.013,
                       .026+.009*np.sin(t*PI)), -1), .006)
    for center in (.074,.052,.030):
        s = np.linspace(-PI/2,PI/2,11)
        cord(np.stack((.169+s*0,center+.017*np.sin(s),s*0+.026),-1),
             .021*np.cos(s), center!=.052,16)
    for i in range(23):
        a = i*2*PI/23
        t = np.linspace(0,1,14)
        r = .012 + .014*t
        cord(np.stack((.169+.016*t+r*np.cos(a)+.009*t*t,
                       .032-t*(.171+.011*np.sin(a*4)),.026+r*np.sin(a)), -1), .0042, n=6)
    save("token", emblem(), *parts)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    data = np.load(CACHE / "local.npz")
    bamboo(Path(sys.argv[1]) if len(sys.argv)>1 else STAGE, data)
    save("plate", *plate())
    save("egg", *egg(data["profile"]))
    token()
