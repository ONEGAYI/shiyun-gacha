"""手机食器出厂门：在本次烘焙结果与 TR01 交付之间运行，不修改第三方包。"""
from io import BytesIO
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

from compact import compact
from tray_mesh import pack
from tray_quality import assess, failures


# 与原片拼版一致。拆材质槽时由 tools/pack/base.py 复用同一布局。
EGG_SLOTS = (("plate", 16, 896, 1152), ("egg", 1200, 1024, 512))


def palette(png, key):
    # 保持 UV、像素尺寸与护边。浅釉以中位切分保住细渐变，蛋纹和酱色保留反差。
    with Image.open(BytesIO(png)) as atlas:
        if atlas.mode != "RGB" or "transparency" in atlas.info:
            raise ValueError("官方图集应为不透明 RGB；不能直接丢弃透明度")
        output = BytesIO()
        if key == "tea_egg":
            if atlas.size != (1024, 1728):
                raise ValueError("茶叶蛋图集布局已变，请同步检查拆槽")
            result = atlas.copy()
            for slot, top, width, height in EGG_SLOTS:
                crop = atlas.crop((0, top, width, top+height))
                method = Image.Quantize.MEDIANCUT if slot == "plate" else Image.Quantize.MAXCOVERAGE
                layer = crop.quantize(256 if slot == "plate" else 64, method, kmeans=300)
                result.paste(layer.convert("RGB"), (0, top))
        else:
            result = atlas.quantize(256, Image.Quantize.MAXCOVERAGE, kmeans=300)
        result.save(output, "PNG", optimize=True, icc_profile=atlas.info.get("icc_profile"))
        return output.getvalue()


def candidate(raw, level, key):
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
        png = palette(png, key)
    return pack(v, f, png)


def finish(path):
    raw = path.read_bytes()
    rejected = []
    # 从最省的档位开始，每次独立读原模，不能把已经损失的精度当原图。
    for level in (3, 2, 1):
        data = candidate(raw, level, path.stem)
        metrics = assess(raw, data)
        bad = failures(metrics)
        if not bad:
            path.write_bytes(data)
            print(f"{path.stem}: L{level} {len(raw)} -> {len(data)} B", flush=True)
            return dict(model=path.stem, level=level, metrics=metrics, rejected=rejected)
        rejected.append(f"L{level}: " + "、".join(bad))
    raise ValueError(f"{path.stem} 未通过手机画质门槛：" + "；".join(rejected))


def run(folder, report):
    paths = sorted(folder.glob("*.tray"))
    if not paths:
        raise ValueError(f"{folder} 未找到烘焙食器")
    results = [finish(p) for p in paths]
    report.parent.mkdir(exist_ok=True, parents=True)
    report.write_text(json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
