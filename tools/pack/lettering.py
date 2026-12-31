"""把作者提供的题字制成透明白字 PNG，不附带字体或餐品清单。"""
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def render_labels(base: Path, labels: dict[str, str]) -> None:
    """将每个键对应的文字写到 base/feast/ink/<键>.png。"""
    for key in labels:
        if not key or any(c in key for c in "/\\:\0"):
            raise ValueError(f"题字键不能是路径：{key!r}")
    font = ImageFont.truetype(os.environ.get("SHIYUN_CALLIGRAPHY", "simkai.ttf"), 106)
    out = base / "feast/ink"
    out.mkdir(parents=True, exist_ok=True)
    for key, label in labels.items():
        x, y, right, bottom = font.getbbox(label)
        alpha = Image.new("L", (right-x+12, bottom-y+12))
        ImageDraw.Draw(alpha).text((6-x, 6-y), label, font=font, fill=255, stroke_width=1)
        paper = Image.new("RGBA", alpha.size, "white")
        paper.putalpha(alpha)
        paper.save(out / f"{key}.png")
