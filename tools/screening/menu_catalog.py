"""从官方手机菜谱投影样片室图鉴；仅选取已知餐品的预览图。"""
import json
import logging
from pathlib import Path
from zipfile import BadZipFile, ZipFile


CATALOG = Path(__file__).resolve().parents[2] / "art/pack/catalog.json"


def _previews(pack, foods):
    base = Path(pack)
    if base.is_dir():
        base /= "base.sypack"
    paths, groups = {}, {"base": []}
    for food in foods:
        key = food["id"]
        paths[key] = f"assets/shiyun/food/{key}/preview.webp"
        groups.setdefault(food.get("pack", "base"), []).append(key)

    previews = {}
    for owner, keys in groups.items():
        path = base if owner == "base" else base.with_name(f"{owner}.sypack")
        try:
            with ZipFile(path) as archive:
                # 旧版完整单包无需邻包；分包时只读目录指定的包，不从其他包借图。
                available = set(archive.namelist())
                single = owner == "base" and available.issuperset(paths.values())
                for key in (paths if single else keys):
                    if paths[key] not in available:
                        raise KeyError(f"{path.name} 缺少小图 {paths[key]}")
                    previews[key] = archive.read(paths[key])
                    if not previews[key]:
                        raise BadZipFile(f"小图为空：{paths[key]}")
                if single:
                    break
        except BadZipFile as error:
            raise BadZipFile(f"{path.name}：{error}") from error
    return previews


def menu_assets(pack=None, *, strict=False):
    """源码预览可以没有最新烘焙；显式带图发布时要求目录和随附包一致。"""
    book = json.loads(CATALOG.read_text(encoding="utf8"))
    previews = {}
    if pack is not None:
        try:
            previews = _previews(pack, book["foods"])
        except (BadZipFile, KeyError, OSError) as error:
            if strict:
                raise
            logging.warning("本地餐品包不能提供完整预览，改用文字菜单：%s", error)

    facets = book["facets"]
    names = {"group": "类别", **{k: v["name"] for k, v in facets.items()}}
    choices = {k: {} for k in names}
    assets, items = {}, []
    for food in book["foods"]:
        key = food["id"]
        labels = {"group": food["categories"]}
        for axis, spec in facets.items():
            labels[axis] = [spec["tags"][t] for t in food["tags"] if t in spec["tags"]]
        for axis, values in labels.items():
            choices[axis].update(dict.fromkeys(values))
        row = {"id": "shiyun:food/" + key, "name": food["name"], "labels": labels}
        if previews:
            row["image"] = f"food/{key}.webp"
            assets[row["image"]] = previews[key]
        items.append(row)
    axes = [{"id": k, "name": name, "choices": list(choices[k])} for k, name in names.items()]
    assets["menu.json"] = json.dumps({"axes": axes, "items": items}, ensure_ascii=False).encode()
    return assets
