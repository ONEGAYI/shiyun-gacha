"""青花与茶纹的公共原件。生成纹理和三角面，不读写场景或官方餐品。"""
import numpy as np
from PIL import Image

PI = np.pi


def quads(grid):
    a, b, c, d = grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]
    return np.stack((a, b, c, a, c, d), -2).reshape(-1, 3, grid.shape[-1])


def spin(profile, steps=120, start=0):
    r, h = np.asarray(profile).T
    t = np.linspace(start, start + 2*PI, steps+1)[:, None]
    return np.stack((r*np.sin(t), np.broadcast_to(h, (steps+1, len(h))), r*np.cos(t)), -1)


def indexed(image, *parts):
    """按位置与像素坐标一起去重，返回位置、归一化 UV 和 16 位三角索引。"""
    data = np.concatenate([np.concatenate((p, uv), axis=-1) for p, uv in parts]).astype("<f4")
    area = np.cross(data[:, 1, :3]-data[:, 0, :3], data[:, 2, :3]-data[:, 0, :3])
    data = data[np.linalg.norm(area, axis=-1) > 1.e-11]
    if not len(data):
        raise ValueError("模型没有非退化三角形")
    data[:, :, 3:] /= image.size
    points, indices = np.unique(data.reshape(-1, 5), axis=0, return_inverse=True)
    if len(points) >= 65536:
        raise ValueError("GLB 顶点数应低于 65536")
    return points[:, :3], points[:, 3:], indices.astype("<u2")


def rgb(colors):
    return Image.fromarray(np.clip(colors, 0, 255).astype("u1"))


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
    return (tex, (p, (p[:, :, (0, 2)] + .5)*896),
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
    return rgb(col), (quads(grid), quads(uv))
