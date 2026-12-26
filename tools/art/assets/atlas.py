"""把 Blender 分区曝光排进一张 sRGB 图集。"""
import os
from pathlib import Path

from PIL import Image, ImageEnhance

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
CACHE = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'assets'
atlas = Image.new('RGB', (2048, 2048), (154, 93, 49))


def tile(name, origin, turn=False):
    source = Image.open(CACHE / (name + '.png'))
    # 预填竹色，避免轮廓外透明像素在 mipmap 缩小时变成黑边。
    patch = Image.new('RGB', source.size, (150, 86, 40))
    patch.paste(source, mask=source.getchannel('A'))
    # V12 成片的水雾返蓝；静态色留出流火高光空间。
    patch = ImageEnhance.Color(patch).enhance(.89)
    r, g, b = patch.split()
    patch = Image.merge('RGB', (r.point(lambda v: v * 1.02 + 3), g, b.point(lambda v: v + 15)))
    if turn:
        patch = patch.transpose(Image.Transpose.ROTATE_270)
    atlas.paste(patch, origin)


tile('lid', (0, 0))
tile('arch', (1696, 0), True)
tile('arch_top', (1824, 624), True)
tile('cord', (1664, 1248))
for i in range(6):
    tile('side%d' % i, (4 + 340*i, 1672))
atlas.save(CACHE / 'atlas.jpg', quality=94, subsampling=0)
