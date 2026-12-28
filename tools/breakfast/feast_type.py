"""为仅在原型使用的展示字制版。安装包不携带字体。"""
import os
import sys
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
from recipes import MENU

def stamp(out, key, label, font):
    x,y,r,b = font.getbbox(label)
    img = Image.new("L", (r-x+12,b-y+12))
    ImageDraw.Draw(img).text((6-x,6-y),label,font=font,fill=255,stroke_width=1)
    paper = Image.new("RGBA",img.size,"white")
    paper.putalpha(img)
    paper.save(out/(key+".png"))

def render(base, single=None):
    out = base / "feast" / "ink"
    out.mkdir(parents=True,exist_ok=True)
    font = ImageFont.truetype(os.environ.get("SHIYUN_CALLIGRAPHY","simkai.ttf"),106)
    labels = {r.slug:r.name for r in MENU}
    labels.update(tea_egg="茶叶蛋",soy_milk="豆浆",home="早市晴光",wall="今日食签",
                  menu="早市食单",open="今天吃什么",accept="就吃这个",again="整餐重抽",
                  mix="今日搭配",book="食记",mark="食运降临",finish="用餐愉快")
    if single is not None:
        labels = dict([single])
    for key,label in labels.items():
        stamp(out,key,label,font)
    print("signs",len(labels))

if __name__=="__main__":
    render(Path(sys.argv[1]), sys.argv[2:] or None)
