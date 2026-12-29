"""从官方手机菜谱投影样片室图鉴；仅选取已知餐品的预览图。"""
from contextlib import nullcontext
import json
from pathlib import Path
from zipfile import ZipFile


CATALOG = Path(__file__).resolve().parents[2] / "art/pack/catalog.json"


def menu_assets(pack=None):
    book = json.loads(CATALOG.read_text(encoding="utf8"))
    facets = book["facets"]
    names = {"group": "类别", **{k: v["name"] for k, v in facets.items()}}
    choices = {k: {} for k in names}
    assets, items = {}, []
    with (ZipFile(pack) if pack else nullcontext()) as archive:
        for food in book["foods"]:
            key = food["id"]
            labels = {"group": food["categories"]}
            for axis, spec in facets.items():
                labels[axis] = [spec["tags"][t] for t in food["tags"] if t in spec["tags"]]
            for axis, values in labels.items():
                choices[axis].update(dict.fromkeys(values))
            row = {"id": "shiyun:food/" + key, "name": food["name"], "labels": labels}
            if archive:
                row["image"] = f"food/{key}.webp"
                assets[row["image"]] = archive.read(f"assets/shiyun/food/{key}/preview.webp")
            items.append(row)
    axes = [{"id": k, "name": name, "choices": list(choices[k])} for k, name in names.items()]
    assets["menu.json"] = json.dumps({"axes": axes, "items": items}, ensure_ascii=False).encode()
    return assets
