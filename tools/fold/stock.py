"""从正射分版裁出独立双面纸。尖角展宽成矩形 UV，手机网格折回真实轮廓。"""
from pathlib import Path
import sys

from PIL import Image, ImageFilter

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import score


def cut(source, folder):
    folder.mkdir(parents=True, exist_ok=True)

    def save(name, image):
        image.save(folder/(name+'.webp'), quality=95, method=5)

    for side, plate in (('a', 'front'), ('b', 'back')):
        with Image.open(source/(plate+'.png')) as paper:
            density = paper.width/60
            if side == 'a':
                bounds = tuple(round(density*v) for v in (20.12,20.12,39.88,39.88))
                save('river', paper.crop(bounds).convert('RGB'))
            for n in range(8):
                page, lid = score.page(n%4, 0), n >= 4
                line = page.outline(lid)
                coords = []
                for j in (0,3,2,1):
                    u, v = line[j]
                    x, y, _ = page.at(u if side == 'a' else -u, v, lid=lid)
                    coords.extend(((30+x)*density, (30-y)*density))
                w = 768 if side == 'a' and n in (2,3,7) else 464
                size = (w, round(w*(line[2][1]-.09)/19.68))
                image = paper.transform(size, Image.Transform.QUAD, coords, Image.Resampling.BICUBIC)
                save(f'{side}{n}', image.convert('RGB'))

    # 窗外比木格远，散焦量按原物分开给；纸上印层与月箔保留原有纤维。
    for name, width, blur in (('table',1440,.8), ('window',1536,.86), ('hills',1440,1.24),
                              ('lamp',128,1.45), ('cup',192,.94)):
        with Image.open(source/(name+'.png')) as image:
            size = width, round(width*image.height/image.width)
            layer = image.resize(size, Image.Resampling.LANCZOS)
            if name in ('table', 'hills'):
                layer = layer.convert('RGB')
            else:
                layer = layer.convert('RGBa')
            save(name, layer.filter(ImageFilter.GaussianBlur(blur)).convert('RGBA'))

    for name in ('moon', 'wax', 'quay', 'mat'):
        with Image.open(source/(name+'.png')) as image:
            if name == 'mat':
                margin = round(image.width*.006)
                image = image.crop((margin,margin,image.width-margin,image.height-margin)).convert('RGB')
            save(name, image)


if __name__ == '__main__':
    cut(Path(sys.argv[1]), Path(sys.argv[2]))
