"""把作者的餐品目录、TR01 和题字装成可独立使用的资源包，逐包验收后交付。"""
from contextlib import ExitStack
import csv
import json
import ntpath
from pathlib import Path
import re
import shutil
import struct
import tempfile
import zipfile

import food_cost
import sypack
from sypack import require
from tray_model import validate


def _segment(key, field):
    # 这些值会成为本机目录或文件名，不能等到验 ZIP 时才检查。
    require(isinstance(key, str) and re.fullmatch(sypack.SEG, key) and not ntpath.isreserved(key),
            f"{field} 无效：{key}")
    return key


def _read(path, entry=None):
    require(not path.is_symlink() and path.is_file(), f"{path}：需要无链接的普通文件")
    limit = sypack.limit(entry) if entry else sypack.MAX_BYTES
    require(0 < path.stat().st_size <= limit, f"{path}：文件为空或超过 {limit} B")
    return path.read_bytes()


def _write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    # v1 已交付的包内定义以 CRLF 结尾，换主机不应改变字节。
    path.write_text(json.dumps(obj, ensure_ascii=False) + "\n", encoding="utf-8", newline="\r\n")


def _catalog(catalog, namespace, manifests, default_pack):
    source = json.loads(_read(catalog).decode("utf-8"), object_pairs_hook=sypack.unique)
    require(isinstance(source, dict) and isinstance(source.get("facets"), dict)
            and isinstance(source.get("foods"), list) and source["foods"], "目录须含 facets 对象和非空 foods 数组")
    tags = {}
    for axis, facet in source["facets"].items():
        _segment(axis, "分栏 ID")
        require(isinstance(facet, dict) and isinstance(facet.get("tags"), dict), f"{axis} 需要标签映射")
        sypack.label(facet.get("name"), f"{axis}.name")
        for tag, label in facet["tags"].items():
            _segment(tag, "标签 ID")
            sypack.label(label, tag)
            require(tag not in tags, f"重复的标签 {tag}")
            tags[tag] = {"name": label, "facet": f"{namespace}:facet/{axis}"}
    groups = {_segment(key, "包名"): [] for key in manifests}
    ids, models = set(), set()
    for row in source["foods"]:
        require(isinstance(row, dict), "foods 数组中每一项须为餐品对象")
        food_id = _segment(row.get("id"), "餐品 ID")
        model = _segment(row.get("model"), "模型键")
        require(food_id not in ids and model not in models, f"{food_id}：餐品 ID 和模型键必须唯一")
        ids.add(food_id)
        models.add(model)
        sypack.label(row.get("name"), f"{food_id}.name")
        sypack.labels(row.get("categories"), f"{food_id}.categories")
        sypack.labels(row.get("tags"), f"{food_id}.tags")
        key = row.get("pack", default_pack)
        require(isinstance(key, str) and key in groups, f"{food_id} 指向未知资源包：{key}")
        require(set(row["tags"]) <= tags.keys(), f"{model} 引用了未定义的标签")
        groups[key].append(row)
    return groups, models, source["facets"], tags


def prepare(catalog: Path, root: Path, *, namespace: str, manifests: dict[str, Path],
            meshes: Path, lettering: Path, default_pack=None, sources=None, adapters=None):
    """装配到新的包源目录。模型键可指定额外的 (模型目录, 题字目录) 或拆槽函数。"""
    from catalog_stills import thumbnail

    _segment(namespace, "命名空间")
    if default_pack is None and len(manifests) == 1:
        default_pack = next(iter(manifests))
    groups, models, facets, tags = _catalog(catalog, namespace, manifests, default_pack)
    sources = sources or {}
    adapters = adapters or {}
    roots = [(meshes, lettering), *sources.values()]
    for mesh, ink in roots:
        for folder in (mesh, ink):
            require(not folder.is_symlink() and not folder.is_junction(), f"{folder}：素材目录不能使用链接")
    baked = [p.stem for folder in {mesh for mesh, _ in roots} for p in folder.glob("*.tray")]
    keys = set(baked)
    require(len(baked) == len(keys), "重复的食器文件")
    require(keys == models, f"缺少食器 {sorted(models-keys)}，未注册 {sorted(keys-models)}")

    # 每个包在停用其他包后也能按标签筛选。同 ID 分栏与标签始终来自同一份原件。
    for name, items in groups.items():
        require(items, f"资源包没有餐品：{name}")
        manifest = _read(manifests[name], "manifest.json")
        require(sypack.check_json("manifest.json", manifest)["id"] == f"@{namespace}/{name}",
                f"清单 ID 与资源包不符：{name}")
        target = root / name
        target.mkdir()
        (target / "manifest.json").write_bytes(manifest)
        scope = target / "assets" / namespace
        for axis, facet in facets.items():
            _write_json(scope / "facet" / (axis + ".json"), {"name": facet["name"]})
        used = {tag for row in items for tag in row["tags"]}
        for tag, definition in tags.items():
            if name == default_pack or tag in used:
                _write_json(scope / "tag" / (tag + ".json"), definition)
        for row in items:
            folder = scope / "food" / row["id"]
            food = {"name": row["name"], "categories": row["categories"],
                    "tags": [f"{namespace}:tag/{tag}" for tag in row["tags"]]}
            for field in ("aliases", "description"):
                if field in row:
                    food[field] = row[field]
            _write_json(folder / "food.json", food)
            key = row["model"]
            mesh, ink = sources.get(key, (meshes, lettering))
            prefix = f"assets/{namespace}/food/{row['id']}/"
            data = _read(mesh / (key + ".tray"), prefix + "model.tray")
            validate(data)
            require(data[:4] == b"TR01", f"{key}：预览需要 TR01 原模")
            model = adapters[key](data, folder) if key in adapters else data
            (folder / "model.tray").write_bytes(model)
            # 图片签从拆槽前的完整图集拍摄，手机有模型时再按生效的贴图重拍。
            thumbnail(data).save(folder / "preview.webp", lossless=True)
            (folder / "lettering.png").write_bytes(_read(ink / (key + ".png"), prefix + "lettering.png"))
    return groups


def inventory(package, rows, report, *, namespace, pack_name, append=False, special_faces=None, special_kib=None):
    """从已验包的成品读取实际模型、槽位与 ZIP 压缩字节。"""
    require(report.resolve() != package.resolve(), "报表不能覆盖资源包")
    report.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(package) as pack, report.open("a" if append else "w", encoding="utf-8", newline="") as out:
        costs = food_cost.measure(pack, rows, namespace=namespace)
        triangles = {}
        writer = csv.writer(out)
        if not append:
            writer.writerow("key food_id name categories kind vertices triangles atlas_bytes model_bytes "
                            "preview_bytes title_bytes slots packed_bytes pack".split())
        for row in rows:
            folder = f"assets/{namespace}/food/{row['id']}/"
            food = json.loads(pack.read(folder + "food.json"))
            model = pack.read(folder + "model.tray")
            kind, n, m, tail = struct.unpack_from("<4sIII", model)
            slots = validate(model) if kind == b"TR02" else []
            triangles[row["id"]] = m // 3
            writer.writerow([row["model"], f"{namespace}:food/{row['id']}", food["name"], " ".join(food["categories"]),
                             kind.decode(), n, m//3, 0 if slots else tail, len(model),
                             pack.getinfo(folder + "preview.webp").file_size,
                             pack.getinfo(folder + "lettering.png").file_size,
                             " ".join(s.name + "=" + (s.layout or "") for s in slots),
                             costs[row["id"]], row.get("pack", pack_name)])
    food_cost.check_faces(triangles, special_faces=special_faces)
    food_cost.check(costs, package.stat().st_size, special_kib=special_kib)
    print(f"{package.name}：{len(rows)} 道餐品，{package.stat().st_size} B")


def build(catalog: Path, *, namespace: str, manifests: dict[str, Path], meshes: Path, lettering: Path,
          outputs: dict[str, Path], report: Path, default_pack=None, sources=None, adapters=None,
          special_faces=None, special_kib=None):
    """按 manifests 的包顺序、catalog 内的餐品顺序，生成各包和合并的 CSV 清单。"""
    require(manifests and manifests.keys() == outputs.keys(), "资源包清单与输出必须一一对应")
    require(all(p.suffix == ".sypack" for p in outputs.values()), "输出须为 .sypack")
    targets = [*outputs.values(), report]
    paths = {p.resolve() for p in targets}
    require(len(paths) == len(targets), "输出路径不能重复")
    require(all(p.resolve() not in paths for p in (catalog, *manifests.values())), "输出不能覆盖目录或清单")
    report_dir = report.resolve().parent
    for mesh, ink in [(meshes, lettering), *(sources or {}).values()]:
        require((report.suffix.lower(), report_dir) not in
                {(".tray", mesh.resolve()), (".png", ink.resolve())}, "输出不能覆盖模型或题字")
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
    require(all(not p.is_symlink() and (not p.exists() or p.is_file()) for p in targets), "输出须为普通文件")
    with tempfile.TemporaryDirectory(dir=report.parent) as temp, ExitStack() as stack:
        root = Path(temp) / "source"
        root.mkdir()
        groups = prepare(catalog, root, namespace=namespace, manifests=manifests, meshes=meshes,
                         lettering=lettering, default_pack=default_pack, sources=sources, adapters=adapters)
        staged_report = Path(temp) / "catalog.csv"
        staged = {}
        for name, rows in groups.items():
            order = [f"{namespace}:food/{row['id']}" for row in rows]
            # 作者可将包和报告放在不同卷。各自在目标目录暂存，最后只做同卷替换。
            target = outputs[name]
            package = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=target.parent))) / target.name
            sypack.build(root / name, package, food_order=order)
            inventory(package, rows, staged_report, namespace=namespace, pack_name=name, append=bool(staged),
                      special_faces=special_faces, special_kib=special_kib)
            staged[package] = target
        # 包与清单是同一批。备份留在各自输出所在卷，后续文件被占用时逆序还原。
        staged[staged_report] = report
        with ExitStack() as rollback:
            for source, target in staged.items():
                previous = source.with_name(source.name + ".previous")
                if target.exists():
                    shutil.copy2(target, previous)
                source.replace(target)
                if previous.exists():
                    rollback.callback(previous.replace, target)
                else:
                    rollback.callback(target.unlink, missing_ok=True)
            rollback.pop_all()
