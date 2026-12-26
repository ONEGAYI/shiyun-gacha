"""把三张原画打包成首页与揭晓画面使用的五张 WebP。"""
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / 'art/illustrations'
GENERATED = ROOT / 'app/build/generated/shiyun'


def bake():
    market = Path(os.environ.get('SHIYUN_STAGE', GENERATED/'assets/stage')) / 'market'
    drawable = Path(os.environ.get('SHIYUN_RES', GENERATED/'res')) / 'drawable-nodpi'
    work = Path(os.environ.get('SHIYUN_WORK', ROOT/'app/build/tmp/shiyun/illustrations'))
    for directory in (market, drawable, work):
        directory.mkdir(parents=True, exist_ok=True)

    magick = os.environ.get('MAGICK', 'magick')
    env = dict(os.environ, MAGICK_TEMPORARY_PATH=str(work))

    def encode(source, target, *options):
        subprocess.run([magick, ART/source, *options, target], env=env, check=True)
        print(target.name, target.stat().st_size, 'bytes')

    for name, x in [('bridge', 3), ('willow', 727), ('festival', 1451)]:
        encode('horizons.png', market/f'{name}.webp',
               '-crop', f'718x718+{x}+3', '+repage', '-quality', '96')
    encode('fortune.png', drawable/'fortune.webp',
           '-crop', '592x1316+597+3', '+repage', '-quality', '96')
    # 保留 ImageMagick 对透明边缘的原始滤镜与量化，不能先经 8 位 PNG 中转。
    encode('wordmark.png', drawable/'wordmark.webp',
           '-trim', '+repage', '-resize', '1100x', '-quality', '97')


if __name__ == '__main__':
    bake()
