"""把拆开的 V12 笼体、盖、碟、蛋与食签导出为各一张图集的静态网格。"""
import io
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from check import BUILD, STAGE, mesh

CACHE = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'players'
OUT = STAGE / "acting"
PI = np.pi


def quads(grid):
    a, b, c, d = grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]
    return np.stack((a, b, c, a, c, d), -2).reshape(-1, 3, grid.shape[-1])


def spin(profile, steps=120, start=0):
    r, h = np.asarray(profile).T
    t = np.linspace(start, start + 2*PI, steps+1)[:, None]
    return np.stack((r*np.sin(t), np.broadcast_to(h, (steps+1, len(h))), r*np.cos(t)), -1)


def save(name, image, *parts):
    # 顶点重用必须同时匹配几何和贴图接缝。
    data = np.concatenate([np.concatenate((p, uv), axis=-1) for p, uv in parts]).astype("<f4")
    area = np.cross(data[:, 1, :3]-data[:, 0, :3], data[:, 2, :3]-data[:, 0, :3])
    data = data[np.linalg.norm(area, axis=-1) > 1.e-11]
    data[:, :, 3:] /= image.size
    points, indices = np.unique(data.reshape(-1, 5), axis=0, return_inverse=True)
    xyz = points[:, :3]
    assert len(points) < 65536
    jpg = io.BytesIO()
    image.save(jpg, format="JPEG", quality=95, subsampling=0)
    binary = bytearray()
    views = []
    for item in (xyz.tobytes(), points[:, 3:].tobytes(), indices.astype("<u2").tobytes(), jpg.getvalue()):
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(item)))
        binary.extend(item)
        binary.extend(bytes(-len(binary) % 4))
    doc = dict(
        asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, TEXCOORD_0=1),
                                      indices=2, material=0, mode=4)])],
        extensionsUsed=["KHR_materials_unlit"],
        materials=[dict(doubleSided=True, extensions=dict(KHR_materials_unlit={}),
                        pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))],
        textures=[dict(source=0)], images=[dict(bufferView=3, mimeType="image/jpeg")],
        accessors=[
            dict(bufferView=0, componentType=5126, type="VEC3", count=len(xyz),
                 min=xyz.min(0).tolist(), max=xyz.max(0).tolist()),
            dict(bufferView=1, componentType=5126, type="VEC2", count=len(xyz)),
            dict(bufferView=2, componentType=5123, type="SCALAR", count=indices.size)
        ],
        bufferViews=views, buffers=[dict(byteLength=len(binary))])
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    path = OUT / (name + ".glb")
    with path.open("wb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(header)+len(binary), len(header), b"JSON"))
        f.write(header)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        f.write(binary)
    print(name, image.size, len(xyz), "vertices", indices.size//3, "triangles", path.stat().st_size)


def rgb(colors):
    return Image.fromarray(np.clip(colors, 0, 255).astype("u1"))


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


def field(n):
    s = (np.arange(n, dtype="f")+.5) / n
    return np.meshgrid(s, s)


def ink(c, mask, color):
    return c + (color-c) * np.clip(mask, 0, 1)[..., None]


def bell(x, w):
    return np.exp(-(x/w)**2)


def plate():
    # 白瓷胎：青花双圈内的缠枝小瓣，铜色细金口与冰裂高光。
    u, v = field(896)
    x, z = u-.5, v-.5
    r, a = np.hypot(x, z), np.arctan2(z, x)
    shade = 1 - .1*bell(r-.37, .09) - .11*x + .09*z
    shade += .12*bell(r-.401, .016) * np.sin(a*2)**8
    shade += .06*bell(r-.445, .012) + .05*bell(r-.461, .006)
    cobalt = np.maximum.reduce([bell(r-k, w) for k, w in
                                  ((.314,.0016),(.329,.0016),(.404,.0017),(.427,.002),(.441,.005))])
    petal = np.hypot(1.1*(r-.366), .059*np.sin(12*a))
    cobalt += .86*bell(petal,.009) + .63*bell(petal-.014,.0018)
    cobalt += .91*bell(r-.365-.008*np.sin(24*a),.0014)
    cobalt += .83*bell(r-.378-.004*np.sin(48*a),.004)*np.cos(12*a+PI/2)**10
    base = ink(shade[...,None]*(239, 243, 237), cobalt, (26, 73, 121))
    base = ink(base, bell(r-.457,.0023), (186, 132, 65))
    base = ink(base, bell(r-.464,.003), (255, 254, 228))
    tex = Image.new("RGB", (896, 1152))
    tex.paste(rgb(base))
    # 碟面沿用实景剖面；下半部单独分配釉色，光照不会穿到背面。
    ramp = np.array([(87,61,43), (136,109,87), (177,155,132), (225,215,201), (254,252,241)], dtype="u1")
    tex.paste(Image.fromarray(ramp[:,None]).resize((896,256)), (0,896))
    top = [(.472,.056), (.470,.064), (.464,.068), (.458,.069), (.450,.066), (.436,.058),
           (.404,.044), (.358,.027), (.3,.013), (.254,.006), (.204,.002), (.144,0), (0,0)]
    foot = [(0,-.033), (.14,-.033), (.152,-.036), (.159,-.045), (.162,-.061),
            (.165,-.064), (.181,-.064), (.185,-.061), (.19,-.041), (.198,-.035),
            (.218,-.031), (.272,-.024), (.344,-.007), (.407,.014), (.449,.033), (.466,.045), (.472,.056)]
    p = quads(spin(top, 144))
    b = quads(spin(foot, 144))
    save("plate", tex, (p, (p[:, :, (0, 2)] + .5)*896),
         (b, np.stack((448+800*b[:,:,0], 1030+b[:,:,1]*1760), -1)))


def fracture(x, y, z, sites):
    # 球面上的裂纹：次近、最近两个裂纹源的距离差。避免极点拉伸和经线拼缝。
    d0 = np.full_like(x, 1000)
    d1 = d0
    for a, b, c in sites:
        d = (x-a)**2 + (y-b)**2 + (z-c)**2
        d1 = np.minimum(d1, np.maximum(d, d0))
        d0 = np.minimum(d0, d)
    return np.sqrt(d1) - np.sqrt(d0)


def egg(profile):
    rng = np.random.default_rng(1682)
    u = (np.arange(1024, dtype="f")[None, :]+.5) / 1024
    v = (np.arange(512, dtype="f")[:, None]+.5) / 512
    t = u * (2*PI)
    lat = (v-.5)*PI
    x, y, z = np.sin(t)*np.cos(lat), np.sin(lat), np.cos(t)*np.cos(lat)
    # 固定在蛋的局部坐标，手敲后细裂缝沿主缝渗出，谱噪声在裂缝两边产生茶晕。
    def veins(phase):
        w = 0.
        for k in (7, 16, 38, 90, 180):
            w += np.sin(k*(x-.48*z)+phase) * np.sin(k*(.72*y+z)-phase) * (k/7)**-.68
        return w

    a, b, c = (veins(k) for k in (.38, 2., 4.7))
    vx, vy, vz = x+.057*a, y+.048*b, z+.06*c

    def network(n):
        sites = rng.normal(size=(n, 3)).astype("f")
        sites /= np.linalg.norm(sites, axis=1, keepdims=True)
        return fracture(vx, vy, vz, sites)

    main, small, hair = network(23), network(83), network(154)
    # 浸润的卤晕宽而浅，细线断续；亮部不烘窗影，交给实时的湿亮层。
    soak = .76 + .19*np.sin(3*x-4*y+z) + .11*a
    stain = soak*(.28*bell(main,.19) + .39*bell(main,.047) + .44*bell(main,.011))
    # 顺着主缝分出断续的细线；更浅一层只在卤水积聚处染色，不铺满蛋白。
    spread = np.clip(.62+.31*np.sin(8*x+6*z+1.8*b)+.23*c, 0, 1)
    stain += (.08+.23*spread+.16*bell(main,.12))*bell(small,.012)
    stain += .19*spread*bell(hair,.009)*bell(small,.075)
    stain += .083*spread*bell(small,.041)
    stain += .023*np.sin(21*a+11*b+7*c)*bell(main,.16)
    stain += .017*rng.standard_normal(x.shape)
    custard = (247,212,162) + (5*a+5*b)[...,None]
    tea = ink(custard, stain, (146, 60, 23))
    col = ink(tea, .41*soak*bell(main,.007), (102, 38, 20))
    grid = spin(profile[:, ::-1], 80)
    uv = np.stack(np.meshgrid(np.arange(81)*1024/80, np.linspace(0,512,len(profile)), indexing="ij"), -1)
    save("egg", rgb(col), (quads(grid), quads(uv)))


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
    plate()
    egg(data["profile"])
    token()
