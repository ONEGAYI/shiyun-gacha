"""青花分水：把山、桥、瓦、柳的深浅墨层画成环带，在曲面上施釉。"""
from functools import lru_cache
from math import sin, cos, pi
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


@lru_cache
def canal():
    rng = random.Random(517)
    r = rng.uniform
    image = Image.new('L', (1536, 370))
    draw = ImageDraw.Draw(image)

    def pen(pts, tone, width=2):
        draw.line(pts, tone, width, joint='curve')

    def wash(pts, tone, edge=None):
        draw.polygon(pts, tone)
        if edge:
            pen(pts+[pts[0]], edge)

    for layer in range(3):
        ridge = []
        for x in range(0, 1536, 3):
            y = 73 + layer*45 + 21*sin(x*.022 + layer) + 18*cos(x*.031) + 33*sin(x*.014)
            ridge.append((x, y+r(-4, 4)))
        wash(ridge + [(1536, 258), (0, 258)], 23 + layer*13)
    for i in range(130):
        x = r(-50, 1536)
        y = r(20, 220)
        pen([(x, y), (x+r(30, 170), y-4)], rng.randint(1, 31), rng.randint(1, 6))
    draw.rectangle((0, 258, 1536, 370), 7)
    for x in range(0, 1536, 4):
        y = r(254, 275)
        pen([(x, y), (x+r(1, 20), y+1)], rng.randint(30, 125), 2)
    image = image.filter(ImageFilter.GaussianBlur(2))
    draw = ImageDraw.Draw(image)

    def house(x, y, w, h):
        # 硬山顶、小窗、沿河粉墙
        b = y-h
        wash([(x, y), (x, b), (x+w, b), (x+w, y)], 13, 207)
        draw.rectangle((x+w*.72, b, x+w, y), 94)
        for i in range(6):
            xx = x + (i+.2)*w*.114
            pen([(xx, b), (xx, y)], 190, 3)
            draw.rectangle((xx+3, b+6, xx+w*.078, y-10), 215)
            pen([(xx+6, b+8), (xx+6, y-16)], 88, 1)
        pen([(x, y-13), (x+w, y-13)], 165, 4)
        top = b - w*.22
        eave = [(x-.11*w, b-10), (x+.01*w, b), (x+.57*w, b+4), (x+.76*w, b-3)]
        wash([(x+.18*w, top-2), (x+.82*w, top)] + eave[::-1], 223, 247)
        for i in range(13):
            xx = x+.18*w+i*.048*w
            pen([(xx, top), (xx-.16*w, b-4)], rng.randint(115, 196), 2)
        wash([(x+.82*w, top), (x+w*1.12, b-9), (x+.76*w, b-3)], 124, 217)
        pen([(x+.1*w, top-7), (x+.23*w, top-2), (x+.81*w, top-1), (x+.9*w, top-6)], 242, 4)
        pen(eave, 252, 3)

    for x in (55, 199, 310, 1170, 1270, 1398):
        house(x, 220, 119, r(50, 87))
    house(152, 141, 165, 47)
    house(74, 249, 188, 76)
    house(264, 253, 143, 61)
    house(1242, 256, 210, 90)
    for x, w in ((0, 494), (1100, 436)):
        for i in range(62):
            y = r(241, 289)
            u = r(x, x+w)
            pen([(u, y), (u+r(8, 54), y-2)], rng.randint(70, 246), rng.randint(2, 7))
    for k in range(5):
        pts = [(x, 258-80*sin(pi*(x-663)/440)+k*6) for x in range(663, 1104, 5)]
        pen(pts, (211, 87, 152, 128, 227)[k], 6)
    for x, y in pts[2:-1:5]:
        pen([(x, y-25), (x, y-44)], 229, 4)
        draw.ellipse((x-3, y-47, x+3, y-42), 182)
    pen([(x, y-38) for x, y in pts], 162)
    for x in (666, 1100):
        for i in range(32):
            u, y = x+r(-66, 48), r(253, 280)
            pen([(u, y), (u+r(3, 37), y-3)], rng.randint(38, 219), 3)
    for x, y, scale in ((1157, 261, .68), (465, 270, 1), (30, 254, .53)):
        for j in range(7):
            xx = x+r(-89, 129)*scale
            yy = y-r(162, 244)*scale
            pen([(x, y), (x-10, y-91*scale), (xx-38, yy+24), (xx, yy)], 175, 5)
            for i in range(13):
                a, b = xx+r(-33, 52), yy+r(-8, 24)
                l = int(r(45, 145)*scale)
                strand = [(a+sin(q*.041)*7+q*.28, b+q) for q in range(l)]
                pen(strand, rng.randint(66, 200), 1)
                for u, v in strand[::6]:
                    pen([(u, v), (u+r(-7, 5), v+8)], rng.randint(70, 229), 2)
    reflection = image.crop((0, 162, 1536, 276)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    for y in range(276, 370):
        j = y-276
        image.paste(reflection.crop((0, j, 1536, j+1)).point(lambda v: v*.52*(1-j/120)), (rng.randint(-15, 16), y))
    for i in range(300):
        x, y = r(-40, 1536), r(267, 366)
        pen([(x, y), (x+r(4, 51), y)], rng.randint(0, 131), rng.randint(1, 3))
    return np.array(image.filter(ImageFilter.GaussianBlur(.84)), dtype=float)/255
