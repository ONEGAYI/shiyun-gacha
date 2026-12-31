"""按目录归属装配各个官方包，再交给通用 shiyun-pack build 写入和验包。"""
import argparse
import csv
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

import numpy as np
from PIL import Image

import food_cost
from sypack import require
from tray_model import Slot, encode, validate

HERE = Path(__file__).resolve().parent
ART = HERE.parents[1] / "art" / "pack"
PACKS = {"base": "manifest.json", "drinks-soups": "drinks-soups.json", "western": "western.json"}
sys.path.insert(0, str(HERE.parent / "breakfast"))


def tea_egg(data, folder):
    """还原 tray_mesh.from_actors 拼版前的材质坐标。原模型不重新定向、不重新烘焙光照。"""
    from mobile_trays import EGG_SLOTS
    validate(data)
    kind, n, m, length = struct.unpack_from("<4sIII", data)
    require(kind == b"TR01" and length, "茶叶蛋须来自原片的青花与茶纹烘焙")
    vertices = np.frombuffer(data, "<f4", n*14, 16).reshape(-1, 14).copy()
    faces = np.frombuffer(data, "<u4", m, 16 + n*56).reshape(-1, 3)
    atlas = Image.open(BytesIO(data[-length:])).convert("RGB")
    # tools/art/players/export.py：青花 896×1152，茶纹 1024×512；上下各留 16 像素。
    require(atlas.size == (1024, 1728), "青花或茶纹原件尺寸已变，请重新核对拼版与布局标识")
    textures = folder / "textures"
    textures.mkdir()
    indices, slots = [], []
    for weight, (slot, top, width, height) in enumerate(EGG_SLOTS):
        # 原片中盘为刚性、蛋随惯性轻移；面内权重一致，承影面细分后仍可准确归槽。
        selected = vertices[:, 11] == weight
        uv = (vertices[selected, 12:] * atlas.size - [0, top]) / [width, height]
        require(uv.size and uv.min() >= -1e-6 and uv.max() <= 1.000001, f"茶叶蛋 {slot} UV 不在原件内")
        vertices[selected, 12:] = uv.clip(0, 1)
        indices.append(faces[selected[faces[:, 0]]])
        slots.append(Slot(slot, slot + "-v1", indices[-1].size, True))
        layer = atlas.crop((0, top, width, top + height))
        # 槽位已各自量化。只在无损时恢复索引，不能让 RGB 中间图重新撑大交付包。
        if layer.getcolors(256) is not None:
            layer = layer.quantize(256, Image.Quantize.MEDIANCUT)
        layer.save(textures / (slot + ".png"), optimize=True)
    return encode(vertices, np.concatenate(indices), slots)


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False) + "\n", encoding="utf-8")


def prepare(generated, root):
    from catalog_stills import thumbnail
    source = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))
    rows = source["foods"]
    models = {row["model"] for row in rows}
    baked = {p.stem for batch in ("feast-trays", "dinner-bowl")
             for p in (generated / batch / "assets/feast/mesh").glob("*.tray")}
    require(rows and len(models) == len(rows) == len({r["id"] for r in rows}), "餐品 ID 和模型键必须唯一")
    require(baked == models, f"缺少食器 {sorted(models-baked)}，未注册 {sorted(baked-models)}")
    # 统一目录只存一份。归属由制片者指定，不能靠“粥汤”“饮品”等可交叉分类推断。
    groups = {key: [] for key in PACKS}
    for row in rows:
        key = row.get("pack", "base")
        require(key in groups, f"{row['id']} 指向未知官方包：{key}")
        groups[key].append(row)

    # 每个包在停用其他包后也能按标签筛选。相同 ID 的分栏与标签始终来自同一份原件。
    tags = {}
    for axis, facet in source["facets"].items():
        for tag, label in facet["tags"].items():
            require(tag not in tags, f"重复的标签 {tag}")
            tags[tag] = {"name": label, "facet": "shiyun:facet/" + axis}
    for name, items in groups.items():
        require(items, f"官方包没有餐品：{name}")
        target = root / name
        target.mkdir()
        manifest = ART / PACKS[name]
        require(json.loads(manifest.read_text(encoding="utf-8"))["id"] == "@shiyun/" + name,
                f"官方包 ID 与文件名不符：{name}")
        shutil.copyfile(manifest, target / "manifest.json")
        scope = target / "assets/shiyun"
        for axis, facet in source["facets"].items():
            write_json(scope / "facet" / (axis + ".json"), {"name": facet["name"]})
        used = {tag for row in items for tag in row["tags"]}
        for tag, definition in tags.items():
            if name == "base" or tag in used:
                write_json(scope / "tag" / (tag + ".json"), definition)
    for row in rows:
        key = row["model"]
        require(set(row["tags"]) <= tags.keys(), f"{key} 引用了未定义的标签")
        folder = root / row.get("pack", "base") / "assets/shiyun/food" / row["id"]
        food = {"name": row["name"], "categories": row["categories"],
                "tags": ["shiyun:tag/" + tag for tag in row["tags"]]}
        for field in ("aliases", "description"):
            if field in row:
                food[field] = row[field]
        write_json(folder / "food.json", food)
        mesh = "dinner-bowl" if key == "braise" else "feast-trays"
        ink = "dinner-bowl" if key == "braise" else "feast-signs"
        data = (generated / mesh / "assets/feast/mesh" / (key + ".tray")).read_bytes()
        model = tea_egg(data, folder) if key == "tea_egg" else data
        (folder / "model.tray").write_bytes(model)
        # 图片签备用；手机菜单有模型时从当前赢家逐槽重拍。
        thumbnail(data).save(folder / "preview.webp", lossless=True)
        shutil.copyfile(generated / ink / "assets/feast/ink" / (key + ".png"), folder / "lettering.png")
    return groups


def inventory(package, rows, report, *, append=False):
    report.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(package) as pack, report.open("a" if append else "w", encoding="utf-8", newline="") as out:
        costs = food_cost.measure(pack, rows)
        triangles = {}
        writer = csv.writer(out)
        if not append:
            writer.writerow("key food_id name categories kind vertices triangles atlas_bytes model_bytes "
                            "preview_bytes title_bytes slots packed_bytes pack".split())
        for row in rows:
            folder = "assets/shiyun/food/" + row["id"] + "/"
            food = json.loads(pack.read(folder + "food.json"))
            model = pack.read(folder + "model.tray")
            kind, n, m, tail = struct.unpack_from("<4sIII", model)
            slots = validate(model) if kind == b"TR02" else []
            triangles[row["id"]] = m // 3
            writer.writerow([row["model"], "shiyun:food/" + row["id"], food["name"], " ".join(food["categories"]),
                             kind.decode(), n, m//3, 0 if slots else tail, len(model),
                             pack.getinfo(folder + "preview.webp").file_size,
                             pack.getinfo(folder + "lettering.png").file_size,
                             " ".join(s.name + "=" + s.layout for s in slots), costs[row["id"]], row.get("pack", "base")])
    food_cost.check_faces(triangles)
    food_cost.check(costs, package.stat().st_size)
    print(f"{package.name}：{len(rows)} 道餐品，{package.stat().st_size} B")


def build(generated, package, report):
    package.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=package.parent) as temp:
        root = Path(temp) / "source"
        root.mkdir()
        groups = prepare(generated, root)
        staged_report = Path(temp) / "catalog.csv"
        outputs = []
        for name, rows in groups.items():
            order = Path(temp) / "foods.txt"
            order.write_text("".join("shiyun:food/" + row["id"] + "\n" for row in rows), encoding="utf-8")
            target = package if name == "base" else package.with_name(name + ".sypack")
            staged = Path(temp) / target.name
            subprocess.run([sys.executable, "-B", HERE / "cli.py", "build", root / name,
                            "--food-order", order, "-o", staged], check=True)
            inventory(staged, rows, staged_report, append=bool(outputs))
            outputs.append((staged, target))
        # 任何一包未通过都不能提前覆盖上一次的成品或总表。
        report.parent.mkdir(parents=True, exist_ok=True)
        for staged, target in outputs:
            staged.replace(target)
        staged_report.replace(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generated", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("report", type=Path)
    opt = parser.parse_args()
    build(opt.generated, opt.package, opt.report)
