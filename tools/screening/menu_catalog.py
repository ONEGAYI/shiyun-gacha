"""从随附包快照生成样片室图鉴；仅选取已知餐品的预览图。"""
import json
import logging
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pack"))
import market_assets
from pack_list import locked_pack_keys, pack_keys


OFFICIAL_LOCK = Path(__file__).resolve().parents[2] / "art/official.lock.json"


def _preview_groups(lock):
    book = lock["catalog"]
    default = None
    if "packs" in book:
        order = locked_pack_keys(lock)
    else:
        # 旧快照允许省略 base 归属；早期文字菜单快照甚至没有顶层 packs。
        default = "base"
        order = pack_keys({"packs": list(lock["packs"])}) if "packs" in lock else ()
    groups = {owner: [] for owner in order}
    seen = set()
    for food in book["foods"]:
        key, owner = food["id"], food.get("pack", default)
        if not isinstance(owner, str) or (order and owner not in groups):
            raise ValueError(f"{key} 缺少 pack 或指向未知资源包：{owner!r}")
        if key in seen:
            raise ValueError(f"餐品 ID 重复：{key}")
        seen.add(key)
        groups.setdefault(owner, []).append(key)
    if not order:
        pack_keys({"packs": list(groups)})
    for owner, keys in groups.items():
        if not keys:
            raise ValueError(f"资源包没有餐品：{owner}")
    return groups


def _previews(pack, groups):
    entry = Path(pack)
    paths = {key: f"assets/shiyun/food/{key}/preview.webp"
             for keys in groups.values() for key in keys}
    folder = entry if entry.is_dir() else entry.parent
    sources = {folder / f"{owner}.sypack": keys for owner, keys in groups.items()}
    if entry != folder:
        # 显式文件先读。同名分包用清单指定的餐品；未列名的文件必须是完整旧单包。
        sources = {entry: paths} | sources

    previews = {}
    for path, keys in sources.items():
        try:
            with ZipFile(path) as archive:
                available = set(archive.namelist())
                single = path == entry and available.issuperset(paths.values())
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
    """源码预览可以没有随附包；显式带图发布时要求锁定目录里的小图齐全。"""
    lock = market_assets.read_json(OFFICIAL_LOCK)
    book = lock["catalog"]
    groups = _preview_groups(lock)
    previews = {}
    if pack is not None:
        try:
            previews = _previews(pack, groups)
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
