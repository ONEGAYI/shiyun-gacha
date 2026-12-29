"""家庭包的 A 镜头。把场景烘成有深度的空景，摄影机和首道菜用同一坐标系。"""
from argparse import Namespace
from math import cos, sin, atan2, asin, degrees
from pathlib import Path
import os
import subprocess
import sys

import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[2]))  # 直接执行脚本时也可导入 tools 下的定稿剪辑
from motion import DISH, DURATION, SENSOR, FPS, mount, delivery, rig, frame_point, ease

VIEWS = (258, 268, 281, 296, 313, 334, 353, 376, 396, 418, 455, 493, 536)
DIAMETER = 16.8
# 胶片留出四边余量。重投影时在视差较大的景物边缘以相邻机位补上遮挡。
GATE = 1.32
NX, NY = 27, 60


def settings(atlas):
    from tools.art.render_device import cpu_requested
    return Namespace(shot='A', device='CPU' if cpu_requested() else 'AUTO', samples=6, width=540, no_blur=True,
                     empty=True, boat=atlas, bare=False, check=False)


def camera():
    """360 × 800 逻辑画面。把 Blender 的 Z 向上转成 TrayGLCamera 的 Y 向上。"""
    poses = []
    for i in range(VIEWS[0], round(DURATION * FPS)):
        t = i / FPS
        cam = rig('A', t)
        foot = mount(t, DISH)
        basis = cam.basis()
        depth = -(basis[2] @ (foot - cam.eye)) / DIAMETER
        a = delivery(t)[1]
        c, s = cos(a), sin(a)
        r = basis @ [[c, 0, s], [s, 0, -c], [0, 1, 0]]
        angles = atan2(r[2, 1], r[1, 1]), atan2(r[0, 2], r[0, 0]), asin(-r[0, 1])
        poses.append((*frame_point(cam, foot) / 1.5, cam.lens * 10 / depth,
                      *map(degrees, angles), depth))
    return np.array(poses, dtype='<f4')


def sounds():
    """《一匙载舟》1.0 使用实录水声、瓷响与落桌，保留 A 版配乐和原让位曲线。"""
    from tools.lunch.river import field
    from tools.meal_audio import RATE, soundtrack
    return soundtrack(*field.stems(), round(DURATION * RATE))


def record(out):
    from tools.meal_audio import encode
    encode(out, sounds())


def river():
    """皮影层的世界坐标：叶舟姿态、桥脚经纬、桥距、眼点和碗腹的透视尺度。"""
    import compose
    import porcelain_in as entry
    rows = []
    for i in range(VIEWS[0]+1):
        t = i/FPS
        petal = entry._leaf(t) if t < 2.46 else compose.leaf_pose(t, 'A')[:5]
        t = compose.mural_time(t)
        near = entry._distance(t)
        if t < entry._JOIN:
            x, y, height, width, *_ = entry.eye(t)
            horizon = y - height*480/near
        else:
            x = 270+28*sin((t-1.68)*3.25)
            height = 1.34-.54*ease(t, 1.78, 3.)+.25*sin(3.5*t)
            horizon = 532+35*sin(3*t-8)+94*ease(t, 3.88, 4.58)
            y, width = horizon, 0.
        eye = .56*sin((t-1.68)*2.35)*ease(t, 1.7, 2.16)
        rows.append([*petal, x, horizon, near, eye, height, y, width])
    return np.array(rows, dtype='<f4')


def save_layer(out, name, image):
    from PIL import Image
    # 按旧 PNG 在 Android 上的舍入方式做预乘。直接解 WebP 会在半透明边缘相差一级。
    rgba = np.array(image, dtype=np.uint16)
    rgba[..., :3] = (rgba[..., :3] * rgba[..., 3:] + 127) // 255
    Image.fromarray(rgba.astype('u1')).save(out / f'{name}.webp', lossless=True, exact=True, method=6)


def save_view(out, name, image, frame=''):
    # 用各自原有的量化和采样从源图编码一次；optimize 只优化霍夫曼表。
    options = {
        'glaze': dict(quality=93, subsampling=0),
        'shore': dict(quality=94),
        'room': dict(quality=92, subsampling=0),
    }
    image.save(out / f'{name}{frame}.jpg', optimize=True, **options[name])


def ink_layer(glaze, src, width):
    from PIL import Image
    img = Image.fromarray(glaze.cobalt()[np.asarray(src.getchannel('L'))])
    img.putalpha(src.getchannel('A'))
    return img.resize((width, round(src.height*width/src.width)), Image.Resampling.LANCZOS)


def banks(out, market, worktop):
    import compose
    import porcelain_in as entry
    from PIL import Image
    g = compose.g
    river().tofile(out/'river.bin')
    studio = compose.Studio(market=market, worktop=worktop)
    for frame in (0, 20, 27, 34, 42, 54):
        bowl = studio.base(0.) if frame == 0 else entry._enter(frame/FPS, studio)
        save_view(out, 'glaze', bowl, frame)
    # 远岸与近岸分离。中央为真正印到匙底的水乡，画外额外三分之一给摇镜留余幅。
    mural = compose.wide_canal()
    save_view(out, 'shore', mural.crop((540, 72, 1620, 1872)))
    for name, src, width in [('bridge', g.bridge(), 1470), ('willow', g.willow(0), 432)]:
        save_layer(out, name, ink_layer(g, src, width))
    # 拱腹圆筒展开为由洞口向外的同心券石，半径一倍以外的部分被前桥遮住。
    v, u = (np.mgrid[-512:512, -512:512].astype('f')+.5)/128
    r = np.hypot(u, v)
    theta = np.arctan2(abs(v), u)*9.55
    along = 10*(1-1/np.maximum(1., r))
    seam = np.minimum(abs((theta+.5)%1-.5), abs((along+.5*(np.floor(theta)%2))%1-.5))
    level = 26+6*np.cos(np.floor(theta)*43+np.floor(along)*4)
    level += 76*g.clip((1.36-r)*2.8)**2 - 21*g.clip(1-seam*16) + 17*g.clip(1-abs(seam-.085)*22)
    vault = Image.fromarray(g.cobalt()[g.byte(level)])
    vault.putalpha(Image.fromarray(g.byte(255*g.clip((r-1)*128))))
    save_layer(out, 'vault', vault)
    # 在黑白两种底色上取差，留下半透明暖晕和叶缘。飞行、翻面和倒影由屏幕时钟控制。
    bg = [Image.new('RGB', (320, 320), (k, k, k)) for k in (0, 255)]
    for im in bg:
        g.draw_petal(im, 160, 160, 180, 0., 1.)
    black, white = [np.asarray(im, 'f') for im in bg]
    a = np.clip(255-(white-black).mean(2), 0, 255)
    leaf = Image.fromarray(g.byte(black*255/np.maximum(1., a[..., None])))
    leaf.putalpha(Image.fromarray(g.byte(a)))
    save_layer(out, 'leaf', leaf)


def bake(work):
    """只在 Blender 内执行。每张空景在格点上取首个可见表面，分离移动的托盘。"""
    import bpy
    from mathutils import Vector
    import film
    import tableau
    scene, cam, tray, boat = film.build(settings(work))
    uv = np.stack(np.meshgrid(np.linspace(-.5, .5, NX+1), np.linspace(10/9, -10/9, NY+1)), -1)
    for frame in VIEWS:
        t = frame / FPS
        tableau.set_tray(tray, t)
        boat.animate(frame, 'A')
        film.camera_frame(cam, 'A', t)
        cam.data.lens /= GATE
        scene.frame_set(frame)
        scene.render.filepath = str(work / f'{frame}.png')
        bpy.ops.render.render(write_still=True)
        deps = bpy.context.evaluated_depsgraph_get()
        eye = rig('A', t)
        rays = np.column_stack((uv.reshape(-1, 2) * GATE * SENSOR / eye.lens,
                                -np.ones(uv.shape[0]*uv.shape[1]))) @ eye.basis()
        cloud = []
        for ray in rays:
            hit, loc, _, _, obj, _ = scene.ray_cast(deps, Vector(eye.eye), Vector(ray))
            # 金叶没有 parent，但也在匙底上，不能随桌面留在原处。
            carried = obj == boat.leaf
            while obj:
                if obj == tray:
                    carried = True
                    break
                obj = obj.parent
            cloud.append([*(loc if hit else eye.eye + 5000 * ray), float(carried)])
        np.save(work / f'{frame}.npy', np.array(cloud))
        print('空景', frame, flush=True)


def project(points, base, t):
    xyz = points[:, :3].copy()
    mask = points[:, 3] > 0
    prev, a = delivery(base)
    current, b = delivery(t)
    s, c = sin(b-a), cos(b-a)
    xyz[mask] = (xyz[mask] - prev) @ [[c, s, 0], [-s, c, 0], [0, 0, 1]] + current
    eye = rig('A', t)
    view = (xyz - eye.eye) @ eye.basis().T
    scale = 540 * eye.lens / SENSOR / np.maximum(1., -view[:, 2:])
    return (view[:, :2] * [1, -1] * scale + [270, 600]).reshape(NY+1, NX+1, 2)


def cover(pos):
    """画幅外的余量不够时，只延展最外三圈格点，内圈仍对准原物。"""
    for axis, extent in enumerate((540, 1200)):
        xy = pos[:, :, axis] if axis else pos[:, :, axis].T
        for edge, sign, bound in ((xy, -1, -2), (xy[::-1], 1, extent+2)):
            delta = sign * np.maximum(0., sign*(bound-edge[0]))
            edge[:3] += np.array([1., .46, .11])[:, None] * delta


def pack(work, out):
    import cv2
    import room_grid
    from PIL import Image
    with (out / 'room.bin').open('wb') as dest:
        room_grid.write_header(dest, NX, NY, VIEWS)
        for j, frame in enumerate(VIEWS):
            with Image.open(work / f'{frame}.png') as im:
                save_view(out, 'room', im.convert('RGB'), frame)
            cloud = np.load(work / f'{frame}.npy')
            start = VIEWS[max(j-1, 0)]
            end = VIEWS[min(j+1, len(VIEWS)-1)]
            positions = []
            for i in range(start, end+1):
                pos = project(cloud, frame/FPS, i/FPS)
                # 遮挡突变处把视差分摊至相邻格点，保留整张纸的投影连续性。
                soft = cv2.GaussianBlur(pos, (5, 5), .83, borderType=cv2.BORDER_REPLICATE)
                pos[1:-1, 1:-1] = soft[1:-1, 1:-1]
                cover(pos)
                positions.append(np.clip(np.rint(pos*8), -32768, 32767).astype('<i2'))
            room_grid.write_view(dest, positions)


def main():
    task, folder, *args = sys.argv[1:]
    out = Path(folder).resolve()
    out.mkdir(exist_ok=True, parents=True)
    if task == 'camera':
        camera().tofile(out / 'camera.bin')
    elif task == 'sound':
        record(out)
    elif task == 'canal':
        banks(out, *map(Path, args))
    elif task == 'room':
        import compose
        work = Path(args[0]).resolve()
        work.mkdir(exist_ok=True, parents=True)
        compose.ornaments(work)
        subprocess.run([os.environ.get('BLENDER', 'blender'), '-b', '--factory-startup',
                        '--disable-autoexec', '-t', '8', '--python-exit-code', '1', '-P',
                        str(Path(__file__).resolve()), '--', str(work)], check=True)
        pack(work, out)
    else:
        raise ValueError(task)


if __name__ == '__main__':
    if '--' in sys.argv:
        bake(Path(sys.argv[sys.argv.index('--')+1]))
    else:
        main()
