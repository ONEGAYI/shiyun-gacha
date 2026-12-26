"""晨光题签：只输出两张三字拓片，朱砂、五印与逐字动作由 SealPrinter 共用。"""
import argparse
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont


# 原稿设计坐标：字版左沿、宽度、字心、笔画外框。三字一路向右上提。
BLOCKS = (
    (85, 220, (186, 364), (178, 162)),
    (270, 175, (356, 353), (152, 160)),
    (411, 230, (524, 339), (184, 160)),
)


def grain(left, width):
    # 沿用 SealBlocks.letter 各自的砂眼种子与取样次序。四倍采样后缩至双倍字版。
    state = left

    def rand():
        nonlocal state
        state = state * 16807 % 2147483647
        return state / 2147483647

    paper = Image.new("L", (4 * width, 4 * 215), 255)
    pen = ImageDraw.Draw(paper)
    for _ in range(2100):
        rx = 4 * (.2 + rand() ** 6 * 1.2)
        alpha = round((.25 + rand() * .7) * 170)
        x = 4 * rand() * width
        y = 4 * (15 + rand() * 190)
        ry = rx * (.25 + rand())
        pen.ellipse((x-rx, y-ry, x+rx, y+ry), fill=255-alpha)
    return paper.resize((2 * width, 430), Image.Resampling.LANCZOS)


def print_title(name, font):
    sheet = Image.new("RGBA", (1250, 430), "#fff7dc00")
    offset = 0
    for char, (left, width, (cx, cy), (w, h)) in zip(name, BLOCKS, strict=True):
        x0, y0, x1, y1 = font.getbbox(char, stroke_width=2)
        stamp = Image.new("L", (x1-x0, y1-y0))
        ImageDraw.Draw(stamp).text((-x0, -y0), char, fill=255, font=font, stroke_width=2)
        stamp = stamp.rotate(4, Image.Resampling.BICUBIC, expand=True)
        stamp = stamp.crop(stamp.getbbox()).resize((2*w, 2*h), Image.Resampling.LANCZOS)
        block = grain(left, width)
        mask = Image.new("L", block.size)
        mask.paste(stamp, (2*(cx-left)-w, 2*(cy-245)-h))
        sheet.paste("#fff7dc", (offset, 0, offset + width*2, 430),
                    ImageChops.multiply(block, mask))
        offset += width*2
    return sheet


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--font",default=os.environ.get("SHIYUN_CALLIGRAPHY","simkai.ttf"))
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    font=ImageFont.truetype(args.font,410)
    for take,name in [(2,"鲜肉包"),(3,"水蒸蛋")]:
        ink=print_title(name,font)
        ink.save(args.out/f"title{take}.png")


if __name__=="__main__":
    main()
