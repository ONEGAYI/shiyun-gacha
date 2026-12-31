"""手机食器出厂门：压缩本次制作的 TR01，按两机位画质自动退档。"""
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

if __package__:
    from .compact import compact
    from .tray_core import pack
    from .tray_quality import assess, failures
else:
    from compact import compact
    from tray_core import pack
    from tray_quality import assess, failures


def palette(png, key, *, palettes=None):
    with Image.open(BytesIO(png)) as atlas:
        if atlas.mode != "RGB" or "transparency" in atlas.info:
            raise ValueError("图集应为不透明 RGB；不能直接丢弃透明度")
        if palettes and key in palettes:
            size = atlas.size
            result = palettes[key](atlas)
            if result.size != size or result.has_transparency_data:
                raise ValueError(f"{key} 图集量化后须保持原尺寸且不含透明度")
        else:
            result = atlas.quantize(256, Image.Quantize.MAXCOVERAGE, kmeans=300)
        output = BytesIO()
        result.save(output, "PNG", optimize=True, icc_profile=atlas.info.get("icc_profile"))
        return output.getvalue()


def candidate(raw, level, key, *, palettes=None):
    magic, count, size, length = struct.unpack_from("<4sIII", raw)
    end = 16 + count*56 + size*4
    if magic != b"TR01" or len(raw) != end + length:
        raise ValueError("不是本次烘焙的 TR01")
    vertices = np.frombuffer(raw, "<f4", count*14, 16).reshape(-1, 14).astype(float)
    faces = np.frombuffer(raw, "<u4", size, 16+count*56).reshape(-1, 3).astype(np.int32)
    v, f = compact(vertices, faces, textured=bool(length), level=level)
    if length and (not np.array_equal(v[:, 11:], vertices[:, 11:]) or not np.array_equal(f, faces)):
        raise ValueError("带纹理食器的拓扑、活动权重或 UV 已变")
    png = raw[end:]
    if png and level >= 2:
        png = palette(png, key, palettes=palettes)
    return pack(v, f, png)


def finish(path, *, palettes=None):
    """用首个通过画质检查的压缩档替换原文件；全部退档失败时保留原件。"""
    raw = path.read_bytes()
    rejected = []
    # 从最省的档位开始，每次独立读原模，不能把已经损失的精度当原图。
    for level in (3, 2, 1):
        data = candidate(raw, level, path.stem, palettes=palettes)
        metrics = assess(raw, data)
        bad = failures(metrics)
        if not bad:
            path.write_bytes(data)
            print(f"{path.stem}: L{level} {len(raw)} -> {len(data)} B", flush=True)
            return dict(model=path.stem, level=level, metrics=metrics, rejected=rejected)
        rejected.append(f"L{level}: " + "、".join(bad))
    raise ValueError(f"{path.stem} 未通过手机画质门槛：" + "；".join(rejected))


def run(folder, report, *, palettes=None):
    """逐个处理目录里的 .tray 并写 JSON。palettes 可按模型键提供 PIL 图集量化函数。"""
    paths = sorted(folder.glob("*.tray"))
    if not paths:
        raise ValueError(f"{folder} 未找到烘焙食器")
    results = [finish(p, palettes=palettes) for p in paths]
    report.parent.mkdir(exist_ok=True, parents=True)
    report.write_text(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\r\n")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
