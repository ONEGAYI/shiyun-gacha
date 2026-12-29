"""V26.7 手机用原画部件与逐层动作谱。重建原片仍用 painted.py / mobile.py。"""
from math import cos, sin
from pathlib import Path
import argparse
import struct
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

import cv2 as cv
import numpy as np

import cues
import lens
import mobile
import paint_garden as garden
import paint_tumble as bird
import paint_veil as veil
import painted

W, H = lens.W, lens.H
IDENTITY = np.eye(3)
RECESS, LIGHT, HEM = 1, 2, 4
ABOVE, BELOW = 8, 16
GRID_REF, LIGHT_REF = 32, 64
CORNERS = np.array(((0.,0.),(1.,0.),(1.,1.),(0.,1.)))


def rect(x, y, width, height):
    return np.array([[width, 0., x], [0., height, y], [0., 0., 1.]])


def pivot(x, y, angle, scale=1.):
    c, s = scale*cos(angle), scale*sin(angle)
    return np.array([[c, -s, x], [s, c, y], [0., 0., 1.]])


def fixed(points):
    values = np.rint(points*8)
    if not np.all(np.abs(values) < 32768):
        raise ValueError('网格超出 1/8 像素有符号短整型范围')
    return values.astype('<i2').tobytes()


def visible_columns(poses, width):
    """取所有拍真正进镜的最左/右列。石台背面有消失线，不能直接反投影屏幕四角。"""
    # 在纹理的单位方形内裁剪相机视锥，八条边界两两相交，再排除落在外侧的点。
    # 多留两像素屏幕抗锯齿范围；长屏余幅只重投镜内最靠边的四行。
    square = np.array([[1,0,0], [0,1,0], [-1,0,1], [0,-1,1]])
    screen = np.array([[1,0,2], [0,1,2], [-1,0,W+2], [0,-1,H+2]])
    planes = np.concatenate((np.broadcast_to(square, (len(poses),4,3)), screen @ poses), axis=1)
    i, j = np.triu_indices(8, 1)
    points = np.cross(planes[:,i], planes[:,j])
    valid = np.abs(points[...,2]) > 1e-10
    points[valid] /= points[valid,2,None]
    inside = (points @ planes.transpose(0,2,1) >= -1e-7).all(-1)
    cols = points[valid & inside,0] * width
    # 双线性过滤和省电档各留两列，裁去偶数列以保留半采样的原点。
    left = max(0, int(np.floor(cols.min()/2))*2 - 4)
    right = width - max(0, int(np.floor((width-cols.max())/2))*2 - 4)
    return left, right


class Parts:
    """每块纹理只存一次。平面从单位方形投影；变形层先走局部网格再投影。"""
    def __init__(self, out):
        self.folder = out / 'parts'
        self.folder.mkdir(parents=True, exist_ok=True)
        self.names = []
        self.images = []

    def add(self, name, pixels):
        if pixels.shape[2] == 4:
            # 原画插值用预乘色；WebP 存直色，由手机 Bitmap 解码时再做一次预乘。
            pixels = cv.cvtColor(pixels, cv.COLOR_mRGBA2RGBA)
        ok, data = cv.imencode('.webp', pixels, [cv.IMWRITE_WEBP_QUALITY, 97])
        if not ok or name in self.names:
            raise ValueError(name)
        self.names.append(name)
        self.images.append(data)
        return len(self.names)-1

    def save(self, motion):
        regions = {}
        for part, (name, data) in enumerate(zip(self.names, self.images)):
            if name in ('lip', 'under', 'jamb_west', 'jamb_east', 'lintel', 'shaft'):
                poses = [matrix for stack in motion for head, matrix, _ in stack.layers if head[0] == part]
                image = cv.imdecode(data, -1)
                w = image.shape[1]
                left, right = visible_columns(poses, w)
                if right - left < w:
                    # 先解码旧的整张有损 WebP，再无损存取景部分。直接重压会改变木纹和水光。
                    ok, data = cv.imencode('.webp', image[:,left:right], [cv.IMWRITE_WEBP_QUALITY, 101])
                    if not ok:
                        raise ValueError(name)
                    regions[part] = rect(left/w, 0, (right-left)/w, 1)
            data.tofile(self.folder / (name + '.webp'))
        return regions

    def header(self):
        yield struct.pack('<4sHH', b'SG26', lens.COUNT, len(self.names))
        for name in self.names:
            yield bytes([len(name)]) + name.encode('ascii')


class Stack:
    def __init__(self, blocks):
        self.blocks = blocks
        self.layers = []

    def block(self, flag, cols, rows, data):
        # 首次逐字节写入；相同网格可配不同的光，同一块帘子前后可用不同的裁切线。
        key = flag, cols, rows, data
        if key in self.blocks:
            return flag, struct.pack('<H', self.blocks[key])
        self.blocks[key] = len(self.blocks)
        return 0, data

    def put(self, part, matrix, *, alpha=1., flags=0, grid=None, light=None, clip=None):
        if alpha <= 0:
            return
        rows, cols, payload = 0, 0, b''
        if grid is not None:
            rows, cols = grid.shape[0]-1, grid.shape[1]-1
            ref, payload = self.block(GRID_REF, cols, rows, fixed(grid))
            flags |= ref
        if light is not None:
            assert light.shape == (rows+1, cols+1)
            levels = np.clip(np.rint(255*light), 0, 255).astype('u1').tobytes()
            ref, data = self.block(LIGHT_REF, cols, rows, levels)
            flags |= LIGHT | ref
            payload += data
        if clip is not None:
            payload += fixed(clip)
        # 长屏只需重投影真正擦到上下两条余幅的部件。以齐次坐标比较，不除以近零深度。
        xy = CORNERS if grid is None else grid
        yz = xy @ matrix[1:,:2].T + matrix[1:,2]
        if np.min(yz[...,0]-4*yz[...,1]) < 0:
            flags |= ABOVE
        if np.max(yz[...,0]-(H-4)*yz[...,1]) > 0:
            flags |= BELOW
        # 小端，与 SparrowRig.readHeader 对应。9 个 float 为 Android Matrix 行序。
        head = bytes([part, round(255*alpha), flags, cols, rows, 0 if clip is None else len(clip)])
        self.layers.append((head, matrix, payload))

    def encode(self, regions):
        yield struct.pack('<H', len(self.layers))
        for head, matrix, payload in self.layers:
            yield head
            if head[0] in regions:
                matrix = matrix @ regions[head[0]]
            yield struct.pack('<9f', *matrix.flat)
            yield payload


def yard(parts, art):
    wall, jamb, top, front, underside, sashes, leaves, bead = garden.pieces(art)

    def sash(name, images):
        face, _, end = images
        # 同一块镂空木料向背光侧压暗，转到侧面还要画扇口端面。
        panel = parts.add(name, face)
        return panel, (panel, None), parts.add(name + '_end', end)

    windows = [sash(name, images) for name, images in zip(('west', 'east'), sashes)]
    stone = parts.add('stone', top)
    x, y = np.meshgrid(np.linspace(0, 1024, 65), np.linspace(0, 1024, 17))
    grid = np.stack((x, y), -1)
    # 两侧粉墙的远端从未进镜；按相机视锥裁去它们，保留原像素密度。
    crops = {}
    for name, image, plane in [
        ('plaster', wall, ((-56,-10,-4), (56,-10,-4), (-56,-10,-66))),
        ('jamb', jamb, ((-56,0,80), (56,0,80), (-56,0,0))),
    ]:
        corners = np.float64([(0,0,1), (0,H,1), (W,0,1), (W,H,1)])
        samples = []
        for f in range(201):
            if lens.lens(f/30)[0][1] < -32:
                a, b, c = garden.projection(f/30, *plane)
                rays = corners @ np.linalg.inv(np.column_stack((b-a,c-a,a))).T
                samples.extend(rays[:, :2] / rays[:, 2:])
        size = np.array(image.shape[1::-1])
        l, u = np.maximum(0, np.floor(np.min(samples,0)*size)-2).astype(int)
        r, b = np.minimum(size, np.ceil(np.max(samples,0)*size)+2).astype(int)
        def crop(label, left, top, right, bottom):
            w, h = size
            key = parts.add(label, image[top:bottom,left:right])
            return key, rect(left/w, top/h, (right-left)/w, (bottom-top)/h)

        if name == 'plaster':
            crops[name] = [crop(name,l,u,r,b)]
        else:
            # 避免解码花窗中间 1281×1400 的透明区域。切线沿 _jamb 的内孔。
            crops[name] = [crop('lintel',l,u,r,200), crop('jamb_west',l,200,480,b),
                           crop('jamb_east',1761,200,r,b)]

    def put(stack, t, material, origin, right, down):
        a, b, c = garden.projection(t, origin, right, down)
        corners = np.array((a, b, c, b+c-a))
        x, y, z = corners.T
        if any(np.max(k) <= 0 for k in (z, x, y, W*z-x, H*z-y)):
            return
        matrix = np.column_stack((b-a, c-a, a)) / a[2]
        if isinstance(material, tuple):
            key, angles = material
            if angles is None:
                stack.put(key, matrix, flags=RECESS)
                return
            # 石面用原 _wet 的双窗最短距离场，影子随两个铰轴分开。
            stack.put(key, matrix @ np.diag([1/1024,1/1024,1]), grid=grid,
                      light=garden.wet_light(65, 17, angles))
        elif material in crops:
            for key, region in crops[material]:
                transform = matrix @ region
                uv = CORNERS @ transform[:,:2].T + transform[:,2]
                x, y, z = uv.T
                if all(np.max(k) > 0 for k in (x, y, W*z-x, H*z-y)):
                    stack.put(key, transform)
        else:
            stack.put(material, matrix)

    return garden.animate('plaster', 'jamb', stone, parts.add('lip', front),
                          parts.add('under', underside), windows,
                          parts.add('bamboo', leaves), parts.add('dew', bead),
                          put=put, wet=lambda key, angles: (key, angles))


class Joint:
    """眼眶外随骨架做仿射变换。眼皮从脸上取局部经纬，眨眼时向深色睑线挤压。"""
    def __init__(self, parts, name, cut):
        self.cut = cut
        self.id = parts.add(name, np.asarray(cut.data, np.uint8))
        self.parts, self.name, self.lid = parts, name, None

    def draw(self, stack, anchor, scale, angle=0, stretch=(1,1), opacity=1., blink=None):
        m, move = self.cut.transform(anchor, scale, angle, stretch)
        h, w = self.cut.data.shape[:2]
        corners = np.array(((0,0),(0,h),(w,h),(w,0))) @ m.T + move
        if (corners.max(0) < 0).any() or (corners.min(0) >= (W,H)).any():
            return
        affine = np.vstack((np.column_stack((m, move)), (0.,0.,1.)))
        stack.put(self.id, affine @ np.diag([w,h,1]), alpha=opacity)
        if blink and blink[2] >= .02:
            self.blink(stack, affine, *blink)

    def blink(self, stack, matrix, center, radius, amount):
        cut = self.cut
        x, y = cut.center + np.asarray(center)*cut.density
        r = radius*cut.density
        l, u, w, h = int(x-1.55*r), int(y-1.55*r), int(3.1*r), int(3.1*r)
        if self.lid is None:
            eye = cut.data[u:u+h,l:l+w].copy()
            eye[eye[...,3] < 255] = 0  # 倒挂时不让透明的颊边随眼睑运动
            self.lid = self.parts.add(self.name + '_lid', eye)
        xx, yy = np.meshgrid(np.linspace(l,l+w,25), np.linspace(u,u+h,41))
        # 反求 _Cut.blink 的采样式，沿竖直经线移动；眼球、眼睑不是开闭两张画。
        lo, hi = (yy-y)/r-1, (yy-y)/r+1
        for _ in range(14):
            v = .5*(lo+hi)
            d = np.hypot((xx-x)/r, v)
            under = v+np.tanh(12*v)*amount*np.clip(.83-.56*d,0,1) < (yy-y)/r
            lo, hi = np.where(under, v, lo), np.where(under, hi, v)
        stack.put(self.lid, matrix, grid=np.stack((xx, y+r*.5*(lo+hi)), -1))


def sparrow(parts, art):
    def joints(name, cuts):
        return {k:Joint(parts, name+'_'+k, v) for k,v in cuts.items()}
    a = joints('perch', bird._upright(art[0]))
    b = joints('hang', bird._inverted(art[1]))
    toes = Joint(parts, 'toes', bird._toes(art[2]))
    y,x = np.mgrid[-2:2:128j, -2:2:128j]
    soft = np.zeros((128,128,4), np.uint8)
    soft[...,3] = 255*np.exp(-1.5*(x*x+y*y))
    contact = parts.add('contact', soft)

    def shade(stack, pt, rx, ry, strength):
        stack.put(contact, rect(pt[0]-2*rx, pt[1]-2*ry, 4*rx, 4*ry), alpha=strength)

    return bird.animate(a, b, toes, shade)


def splashes(parts):
    leaf = np.zeros((192,192,3), np.uint8)
    painted.fan_shape(leaf, 96, 96, 84, 0., 1.)
    fan = parts.add('ginkgo', np.dstack((leaf, leaf.max(2))))
    water = np.zeros((24,24,4), np.uint8)
    cv.ellipse(water,(12,12),(7,9),-24,5,156,(250,241,212,255),1,cv.LINE_AA)
    cv.circle(water,(10,9),2,(219,249,255,255),-1,cv.LINE_AA)
    bead = parts.add('splash', water)

    def draw(stack,t):
        pose = painted.fan_pose(t)
        if pose:
            x, y, r, a, k = pose
            stack.put(fan, pivot(x, y, a, r/84) @ rect(-96, -96*k, 192, 192*k))
        if 2.59 < t < 3.02:
            for i in range(10):
                x,y,z,r = cues.droplet(t,i)
                if r < .005:
                    continue
                cx,cy = painted.point(t,(x,y,z))
                d = max(1, round(W*r/lens.width_at(t,(x,y,z)))) * 24/7
                stack.put(bead, rect(cx-d/2,cy-d/2,d,d))
    return draw


def lining(t):
    cx, cy = lens.project(t, (0,11,20))
    width = lens.width_at(t, (0,11,20))
    wind = lens.step(t, 4.65, 5.79)
    cols, rows = (32,24) if wind else (1,1)
    u, v = np.meshgrid(np.linspace(.41,1,cols+1), np.linspace(.10,.86,rows+1))
    # 解 paint_veil.lining 的纵向视差，再解水平摆幅；吹近镜头时网格会超出屏幕。
    lo, hi = np.full_like(v,-2.), np.full_like(v,3.)
    for _ in range(17):
        y = .5*(lo+hi)
        r = .51 + (cy-y)*width/156 + .037*np.cos(13*u+4*y-4*t)*wind
        lo, hi = np.where(r > v, y, lo), np.where(r > v, hi, y)
    x = cx + (u-.72-.036*np.sin(6*y-3*t)*wind)*183/width
    return np.stack((x*W,y*H), -1), np.full_like(x,.78+.13*wind)


def outline(sheet):
    """下摆先从中缝钻出来。沿经线围出窗外的部分，不把前景裁成竖直切口。"""
    if sheet.f < 189:
        v = np.linspace(0,1,49)
        left = sheet.center-sheet.radius(v)
        right = sheet.center+sheet.radius(v)

        def side(x):
            r = v
            for _ in range(8):
                r = v-sheet.warp(x,r)[1]
            hem, _, height = sheet.span(x)
            return np.column_stack((x, hem-r*height))

        a, b = side(left), side(right)
        x = np.linspace(left[-1],right[-1],64)
        top = np.column_stack((x,sheet.span(x)[1]))
        return np.vstack(((left[0],1.4),a[:-1],top,b[-2::-1],(right[0],1.4))) * (W,H)
    if sheet.f < 196:
        x = np.linspace(-.01,1.01,97)
        return np.vstack(((-.01,1.4), np.column_stack((x,sheet.span(x)[1])), (1.01,1.4))) * (W,H)
    return None


def billow(sheet):
    # 纹理第一行是金边。原片以屏幕为自变量，反求同一绢面经纬的落点。
    cols, rows = (64,32) if sheet.wind else (48,6)
    u, v = np.meshgrid(np.linspace(0,1,cols+1), np.linspace(0,1,rows+1))
    x, r = .5+(u-sheet.offset)/sheet.zoom, v
    for _ in range(9 if sheet.wind else 1):
        du, dr, wave = sheet.warp(x, r)
        x, r = .5+(u-sheet.offset-du)/sheet.zoom, v-dr
    hem, _, height = sheet.span(x)
    grid = np.stack((W*x,H*(hem-r*height)), -1)
    # 网格色 0..255 代表 0..1.16 倍照度，给迎光滚边留亮度。
    return grid, sheet.light(wave, v)/1.16


def curtain(parts, c):
    def cloth(name, u0, u1, v0, v1, w, h, beta):
        u, v = np.meshgrid(np.linspace(u0,u1,w,dtype='f'), np.linspace(v0,v1,h,dtype='f'))
        face = veil.sample(c, u, v, (w,h))
        return parts.add(name, cv.convertScaleAbs(face, beta=beta))

    lining_id = cloth('lining', .41,1,.10,.86, 600,920,8)
    veil_id = cloth('veil', 0,1,0,1, 960,1256,0)

    def draw(stack,t,front):
        sheet = veil.Billow(t)
        if not front:
            grid, light = lining(t)
            stack.put(lining_id, IDENTITY, grid=grid, light=light)
            if sheet.f >= 189:
                return
        grid, light = billow(sheet)
        stack.put(veil_id, IDENTITY, flags=HEM if sheet.f >= 214 else 0,
                  grid=grid, light=light, clip=outline(sheet) if front else None)
    return draw


def kitchen(parts, empty):
    # F213 后镜头俯角不变。取一张含推近余幅的空桌，暖光和雀影分别跟拍。
    x0, y0, width = painted.framing(10.)
    yy, xx = np.indices((1616,896), np.float32)
    xx -= 88
    yy -= 192
    def background(light):
        return painted.wall_and_table(empty,xx,yy,y0/H,1.,light).astype(np.uint8)
    room = parts.add('room', background(0.))
    shaft = parts.add('shaft', background(1.)[1184:1536,:448])

    mask = np.zeros((448,352), np.uint8)
    painted.shadow_shape(mask,0.,176,152,0.,0.)
    alpha = cv.GaussianBlur(mask,(0,0),2.55)*.51
    shade = parts.add('silhouette', np.dstack((alpha*.39,alpha*.063,alpha*0,alpha)).astype(np.uint8))
    x,y = np.meshgrid(np.linspace(-176,176,33), np.linspace(-152,296,41))
    feather = np.clip((-y-72)/46,0,1)
    beak = np.clip((x-72)/78,0,1)*np.clip((y+3)/10,0,1)

    def draw(stack,t):
        cx, cy, w = painted.framing(t)
        camera = rect(cx, cy, w/width, w/width) @ rect(-x0,-y0,1,1)
        stack.put(room, camera @ rect(-88,-192,896,1616))
        stack.put(shaft, camera @ rect(-88,992,448,352), alpha=lens.step(t,8.,8.52))
        sx, sy, theta, nod = painted.shadow_pose(t)
        if sy < 1510:
            grid = np.stack((x-6*sin(6*t)*feather, y+7*nod*beak), -1)
            stack.put(shade, camera @ pivot(sx,sy,theta), grid=grid)
    return draw


def export(out):
    parts = Parts(out)
    art, empty = painted.read_art(painted.ROOT, with_plate=False)
    outside = yard(parts, art)
    actor = sparrow(parts, art)
    glints = splashes(parts)
    silk = curtain(parts, art[2])
    room = kitchen(parts, empty)
    motion = []
    blocks = {}
    for f in range(lens.COUNT):
        stack = Stack(blocks)
        t = f/lens.FPS
        if f < 201:
            silk(stack,t,False)
            outside(stack,t)
            actor(stack,t)
            glints(stack,t)
        if f >= 214:
            room(stack,t)
        if 165 < f < 238:
            silk(stack,t,True)
        motion.append(stack)
    regions = parts.save(motion)
    with (out / 'rig.bin').open('wb') as stream:
        stream.writelines(parts.header())
        for stack in motion:
            stream.writelines(stack.encode(regions))
    mobile.rail().tofile(out / 'rail.bin')
    return parts.names


def archive(path):
    """为 Gradle Sync 交接本轮精确清单；不扫描任何旧生成目录。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        out = Path(tmp)
        names = export(out)
        with ZipFile(path, 'w') as bundle:
            for name in ('rail.bin', 'rig.bin', *(f'parts/{n}.webp' for n in names)):
                bundle.writestr(ZipInfo(name), (out/name).read_bytes())
        print(f'早雀：{len(names)} 个原画部件与 300 拍动作、摄影表')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('output', type=Path)
    args.add_argument('--archive', action='store_true', help='输出 Gradle 临时归档')
    opts = args.parse_args()
    if opts.archive:
        archive(opts.output)
    else:
        names = export(opts.output)
        print(f'早雀：{len(names)} 个原画部件与 300 拍动作、摄影表')
