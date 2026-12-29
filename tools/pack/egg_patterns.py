"""红曲、金桂与布局不合的薄荷纹：只发一张蛋纹，不重打模型和盘子。"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from sypack import build


def marble(base, vein, alternate):
    # egg-v1 与模板一样，从蛋底到尖端展开。用球面位置生成渗色，接缝左右连贯。
    u = (np.arange(768, dtype="f")[None, :] + .5) * (2 * np.pi / 768)
    v = ((np.arange(384, dtype="f")[:, None] + .5) / 384 - .5) * np.pi
    if alternate:
        v = -v  # 故意使用反向纵轴，模拟不兼容的 egg-v2。
    x, y, z = np.sin(u)*np.cos(v), np.sin(v), np.cos(u)*np.cos(v)
    stain = np.sin(4*x + 3*z) * np.cos(7*y - 3*x)
    grain = np.sin(23*x + 16*z) * np.sin(19*y - 9*z)
    wave = 6*y + 3*x - 4*z + 2*stain + .23*grain
    lines = np.abs(np.sin(wave + .6*np.cos(14*z + 4*y)))
    ink = .78*np.exp(-(lines/.13)**2) + .28*np.exp(-(lines/.42)**2)
    tone = 1. + .08*stain + .06*grain + .11*np.sin(wave)
    color = tone[..., None]*base
    color += (vein - color) * np.minimum(1., ink[..., None])
    return Image.fromarray(np.clip(color, 0, 255).astype("u1"))


def examples(out):
    colors = [
        ("red", "红曲云纹", (190, 39, 29), (255, 207, 122)),
        ("mint", "薄荷纹 · 布局冲突示例", (24, 159, 125), (183, 255, 243)),
        ("gold", "金桂蜜纹", (253, 199, 61), (142, 46, 9)),
    ]
    for key, name, base, vein in colors:
        alternate = key == "mint"
        image = marble(base, vein, alternate)
        for scope, title in (("teahouse", "小茶馆"), ("shiyun", "茶叶蛋")):
            root = out / f"{scope}-{key}"
            texture = f"assets/{scope}/food/egg/textures/egg.png"
            (root / texture).parent.mkdir(parents=True)
            image.save(root / texture)
            pack_id = f"@glaze/{scope}" + ("-mint" if alternate else "")
            manifest = dict(format=1, id=pack_id, name=f"{title} · {name}", authors=["食运制作组"],
                            version="1.1.0" if key == "gold" else "1.0.0",
                            textureLayouts={texture: "egg-v2" if alternate else "egg-v1"})
            (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                encoding="utf-8")
            package = root.with_suffix(".sypack")
            build(root, package)
            print(package, pack_id, manifest["version"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="新的空目录")
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        parser.error("请另选空目录，不覆盖原件")
    examples(output)
