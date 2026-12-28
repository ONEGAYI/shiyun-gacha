"""《折夜成席》手机空景。沿用 V30 原片的灯光、折页、月印和对焦，不生成饭菜。"""
import argparse
from math import asin, atan2, cos, degrees, pi, sin
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import score


DIAMETER = 18.66  # 参照 braise.porcelain 的最大口沿半径 9.33 cm
OPEN = 182


def rail():
    """每帧一行 TrayPose。以画心为光轴，横向 36 mm 对应画内宽 360。"""
    data = bytearray()
    for f in range(score.COUNT):
        camera, dish = score.camera(f), score.meal(f)
        x, y = camera.project(dish.xyz)
        dx, dy, dz = (p-e for p, e in zip(dish.xyz, camera.eye))
        along = -dx*sin(camera.az) + dy*cos(camera.az)
        depth = (along*cos(camera.pitch)-dz*sin(camera.pitch)) / DIAMETER
        width = camera.mm*10 / depth
        _, table = camera.project((*dish.xyz[:2], score.bed(f)+.24))

        # Blender (x,y,z) 在手机中是 (x,z,-y)。俯角不动，把其余三轴
        # Ry(转碗-方位) Rz(-倾斜) Rx(半倾) 重排成 Rz(roll) Rx(tip) Ry(yaw)。
        a, b, c = dish.turn-camera.az, -dish.tilt, dish.tilt*.5
        yaw = atan2(sin(a)*cos(b), cos(a)*cos(c)-sin(a)*sin(b)*sin(c))
        roll = atan2(cos(a)*sin(b)*cos(c)-sin(a)*sin(c), cos(b)*cos(c))
        tip = asin(sin(a)*sin(b)*cos(c)+cos(a)*sin(c))
        data.extend(struct.pack('<10f', 360*x, 640*y, width, degrees(camera.pitch),
                                degrees(yaw), degrees(roll), degrees(tip),
                                depth, 640*(table-y), float(f >= OPEN)))
    return bytes(data)


def cover(f):
    """只裁镜头与食器之间的纸面。四倍取样后缩为左上起算的单通道透明度。"""
    from PIL import Image, ImageDraw

    if f == OPEN:
        return bytes(360*640)
    camera = score.camera(f)
    scale = 4
    pages = [score.page(i, f) for i in range(4)]

    def polygon(page, lid):
        points = []
        for x, y in page.outline(lid):
            a, b, c = page.at(x, y, lid=lid)
            u, v = camera.project((a, b, c+score.bed(f)))
            points.append((u*360*scale, v*640*scale))
        return points

    lids = [polygon(p, True) for p in pages]
    walls = [polygon(p, False) for p in pages]
    standing = pages[0].angle == pi/2
    mask = Image.new('L', (360*scale, 640*scale), 0 if standing else 255)
    draw = ImageDraw.Draw(mask)
    if standing:
        # 内盖还在竖壁上时，先只开出两页之间的六边形。高杯和大投影都不能从匣外漏出。
        left, right = lids[:2]
        draw.polygon([left[0], left[3], left[2], right[3], right[2], right[1]], fill=255)
    for poly in walls + lids:
        # 纸页内面朝镜头时已经退到盘后；左上原点下顺时针才是前挡。
        (x, y), (u, v), (a, b), _ = poly
        if (u-x)*(b-y) > (v-y)*(a-x):
            draw.polygon(poly, fill=0)
            # 包括纸芯厚度和铰链；两页之间不能漏一条亮线。
            draw.line(poly+[poly[0]], fill=0, width=5)
    return mask.resize((360,640), Image.Resampling.BOX).tobytes()


def empty_stage():
    from tools.fold import amber, parlour, studio, vellum

    scene = studio.scene(540, 32)
    parlour.light(scene)
    studio.bake(scene, [parlour.bind(), vellum.bind(), amber.bind()], optics=parlour.close_focus)
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 92
    return scene


def render(folder, frames):
    import bpy

    folder.mkdir(parents=True, exist_ok=True)
    scene = empty_stage()
    for f in frames:
        scene.frame_set(f+1)
        image = folder / f'{f:03d}.jpg'
        scene.render.filepath = str(image)
        result = bpy.ops.render.render(write_still=True)
        if 'FINISHED' not in result or not image.is_file():
            raise RuntimeError(f'未生成 {image}: {result}')
        print('FRAME', f, flush=True)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='fold 资源目录')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--frames', type=int, nargs='+', help='只渲染指定帧，影片帧号 0..299')
    mode.add_argument('--rail-only', action='store_true', help='用工程 Python 只生成摄影表及纸翼遮挡')
    args = parser.parse_args(argv)
    out = args.folder.resolve()
    if args.rail_only:
        out.mkdir(parents=True, exist_ok=True)
        (out/'rail.bin').write_bytes(rail())
        with (out/'cover.bin').open('wb') as target:
            for f in range(OPEN, score.SLAP):
                target.write(cover(f))
        return
    frames = args.frames or range(score.COUNT)
    if any(f not in range(score.COUNT) for f in frames):
        parser.error('影片帧号应在 0..299 内')
    render(out / 'frames', frames)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])
