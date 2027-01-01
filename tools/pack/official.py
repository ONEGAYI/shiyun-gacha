"""锁定或接收食品仓 build/release/ 下的成品。只读本地文件，不制作餐品。"""
import argparse
from contextlib import ExitStack
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

import sypack
from handoff import publish_files
from pack_list import locked_pack_keys, pack_keys
from sypack import require

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "breakfast"))
LOCK = HERE.parents[1] / "art/official.lock.json"
REPORTS = ("catalog.csv", "plates.json", "bowl.json")


def _outputs(names):
    return {name + ".sypack": "packs" for name in names} | {p: "reports/base-pack" for p in REPORTS}


def _read_json(path):
    def unique(pairs):
        # 锁里的审片索引大于包内单个 JSON 对象的 128 项上限。
        obj = dict(pairs)
        require(len(obj) == len(pairs), "JSON 字段重复")
        return obj

    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{path.name}：{error}") from error


def _input(path):
    require(path.is_file() and not path.is_symlink(), f"缺少普通文件：{path}")
    require(0 < path.stat().st_size <= sypack.MAX_BYTES, f"{path.name} 为空或超过 128 MiB")


def _digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def _check_quality(path, expected):
    from tray_quality import failures

    rows = _read_json(path)
    require(isinstance(rows, list), f"{path.name} 需要逐盘画质报告")
    seen = set()
    for row in rows:
        key = row.get("model") if isinstance(row, dict) else None
        label = f"{path.name}：{key}"
        require(isinstance(key, str) and key in expected and key not in seen, f"{label} 重复或不属于本批食器")
        seen.add(key)
        level, rejected = row.get("level"), row.get("rejected")
        require(type(level) is int and level in (1, 2, 3) and isinstance(rejected, list)
                and len(rejected) == 3 - level and all(isinstance(r, str) and r.strip() for r in rejected),
                f"{label} 压缩档位或退档记录不完整")
        metrics = row.get("metrics")
        limits = {"psnr_db": 99, "color_gt8": 1, "silhouette": 1, "patch_mae": 255}
        require(isinstance(metrics, dict) and all(type(metrics.get(k)) in (int, float)
                and 0 <= metrics[k] <= limit for k, limit in limits.items()), f"{label} 缺少有效画质指标")
        bad = failures(metrics)
        require(not bad, f"{label} 未通过手机画质检查：{'、'.join(bad)}")
    require(seen == expected, f"{path.name} 缺少食器：{sorted(expected - seen)}")


def _check_pack(path, rows, facets, tags):
    """通用格式允许覆盖包只带一张图；随附包必须能单独启用且与目录逐项一致。"""
    from PIL import Image

    name = path.stem
    require(rows, f"{name} 没有餐品")
    models = {}
    try:
        manifest = sypack.validate(path, models=models)
    except (ValueError, BadZipFile) as error:
        raise ValueError(f"{path.name}：{error}") from error
    require(manifest["id"] == "@shiyun/" + name, f"{path.name} 清单 ID 不符")
    require(not manifest.get("dependencies"), f"{path.name} 必须可独立启用")
    definitions = {f"assets/shiyun/facet/{axis}.json": {"name": facet["name"]}
                   for axis, facet in facets.items()}
    used = {key for row in rows for key in row["tags"]}
    definitions.update({f"assets/shiyun/tag/{k}.json": value for k, value in tags.items()
                        if name == "base" or k in used})
    assets, foods, layouts = set(), [], {}
    for row in rows:
        folder = f"assets/shiyun/food/{row['id']}/"
        foods.append(folder + "food.json")
        require(row["categories"] and all(set(row["tags"]).intersection(f["tags"]) for f in facets.values()),
                f"{row['id']} 缺少分类或分栏标签")
        food = {k: row[k] for k in ("name", "categories", "aliases", "description") if k in row}
        food["tags"] = ["shiyun:tag/" + tag for tag in row["tags"]]
        definitions[folder + "food.json"] = food
        assets.update(folder + file for file in ("model.tray", "lettering.png", "preview.webp"))
        for slot in models.get(folder + "model.tray", []):
            if slot.mapped:
                texture = folder + "textures/" + slot.name + ".png"
                assets.add(texture)
                if slot.layout:
                    layouts[texture] = slot.layout
    with ZipFile(path) as archive:
        files = [entry.filename for entry in sorted(archive.infolist(), key=lambda item: item.header_offset)
                 if not entry.is_dir()]
        expected = assets | definitions.keys() | {"manifest.json"}
        missing = expected.difference(files)
        extra = set(files) - expected - {"LICENSE", "icon.png"}
        require(not missing and not extra, f"{path.name} 缺少 {sorted(missing)}，未登记 {sorted(extra)}")
        require([p for p in files if p.endswith("/food.json")] == foods, f"{path.name} 餐品顺序与目录不符")
        require(layouts == manifest.get("textureLayouts", {}), f"{path.name} 材质布局与模型不符")
        for key, value in definitions.items():
            require(json.loads(archive.read(key)) == value, f"{path.name}：{key} 与 catalog.json 不符")
        for key in assets:
            if key.endswith("/preview.webp"):
                with archive.open(key) as stream, Image.open(stream) as image:
                    require(image.size == (192, 152) and image.getbbox(), f"{key} 需要非空的 192×152 图片签")
    return manifest


def _same_json(a, b):
    # Python 的对象相等会把 true、1 和 1.0 视为相同的格式版本。
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def _old_pack_order(report):
    # 旧目录没有包序。按已锁定的 CSV 中各包首行恢复，后续仍逐字节比对整份实测报告。
    with report.open(encoding="utf-8", newline="") as source:
        try:
            return list(dict.fromkeys(row.get("pack") for row in csv.DictReader(source)))
        except csv.Error as error:
            raise ValueError(f"{report.name}：{error}") from error


def _stage(release, work, locked=None):
    import collection

    # 只校验将要安装的快照；原目录即使在检查后被换掉，也不会混入未验文件。
    def receive(file):
        source = release / file
        _input(source)
        shutil.copyfile(source, work / file)
        return work / file

    catalog = receive("catalog.json")
    data = _read_json(catalog)
    reports = {file: _digest(receive(file)) for file in REPORTS}
    default_pack = None
    if locked is None:
        names = pack_keys(data)
    else:
        expected = locked.get("reports")
        require(isinstance(expected, dict) and expected.keys() == reports.keys(), "锁内报告清单不符")
        for file, digest in reports.items():
            require(expected[file] == digest, f"{file} 的 SHA-256 与锁不符")
        snapshot = locked.get("catalog")
        # 只有重放同一份旧快照才沿用当时的包顺序和缺省归属。pin 不推断清单。
        if isinstance(snapshot, dict) and "packs" not in snapshot:
            locked = dict(locked, catalog=dict(snapshot, packs=_old_pack_order(work / "catalog.csv")))
            default_pack = "base"
        names = locked_pack_keys(locked)
        require(_same_json(snapshot, data), "catalog.json 与锁不符")
    groups, models, facets, tags = collection._catalog(catalog, "shiyun", names, default_pack)
    _check_quality(work / "plates.json", models - {"braise"})
    _check_quality(work / "bowl.json", models & {"braise"})
    measured = work / "measured.csv"
    packs = {}
    for name, rows in groups.items():
        package = receive(name + ".sypack")
        manifest = _check_pack(package, rows, facets, tags)
        collection.inventory(package, rows, measured, namespace="shiyun", pack_name=name, append=bool(packs),
                             special_faces={"braise": 72_000}, special_kib={"egg": 900, "braise": 1600})
        packs[name] = {"manifest": manifest, "sha256": _digest(package)}
    require(measured.read_bytes() == (work / "catalog.csv").read_bytes(), "catalog.csv 与整包实测清单不符")
    return {"format": 1, "catalog": data, "packs": packs, "reports": reports}


def _legacy(root, work, catalog):
    """独立审片的输入可选；若提供，按模型键锁定旧路径，不把按钮或杂项带入索引。"""
    from tray_model import validate

    result = {}
    with ExitStack() as stack:
        archives = {k: stack.enter_context(ZipFile(work / (k + ".sypack"))) for k in pack_keys(catalog)}
        for row in catalog["foods"]:
            key = row["model"]
            pack = archives[row["pack"]]
            folder = f"assets/shiyun/food/{row['id']}/"
            mesh, ink = ("dinner-bowl", "dinner-bowl") if key == "braise" else ("feast-trays", "feast-signs")
            paths = {f"{mesh}/assets/feast/mesh/{key}.tray": "model.tray",
                     f"{ink}/assets/feast/ink/{key}.png": "lettering.png"}
            if key == "braise":
                paths["dinner-bowl/assets/feast/catalog/braise.png"] = None
            for relative, asset in paths.items():
                path = root / relative
                _input(path)
                require(path.resolve().is_relative_to(root.resolve()), f"{relative} 指向审片目录之外")
                data = path.read_bytes()
                if asset is None:
                    sypack.check_image(relative, data)
                elif key == "tea_egg" and asset == "model.tray":
                    # 旧审片用拆槽前的 TR01，包内是 TR02，不能直接比较字节。
                    validate(data)
                    require(data[:4] == b"TR01", f"{relative} 需要拆槽前的 TR01")
                else:
                    require(data == pack.read(folder + asset), f"{relative} 与随附包不符")
                result[relative] = hashlib.sha256(data).hexdigest()
    return result


def pin(release, lock=LOCK):
    with tempfile.TemporaryDirectory(dir=lock.parent) as temp:
        work = Path(temp)
        candidate = _stage(release, work)
        if (release / "legacy").exists():
            candidate["legacy"] = _legacy(release / "legacy", work, candidate["catalog"])
        data = json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        publish_files({lock: data.encode("utf-8")})


def _check_packs(locked, actual):
    for name, info in actual["packs"].items():
        old = locked["packs"][name]
        require(isinstance(old, dict) and _same_json(old.get("manifest"), info["manifest"]),
                f"{name}.sypack 的清单或版本（{info['manifest']['version']}）与锁不符")
        require(old.get("sha256") == info["sha256"], f"{name}.sypack 的 SHA-256 与锁不符")


def _install(release, build, work, packs):
    def target(directory, file):
        dest = build / directory / file
        require(not dest.is_symlink() and dest.resolve() == build.resolve() / directory / file
                and (not dest.exists() or dest.is_file()) and dest.parent.resolve() != release.resolve(),
                f"{dest} 须为构建目录中的普通文件，不能覆盖发布输入")
        return dest

    staged = {target(directory, file): work / file for file, directory in _outputs(packs).items()}
    receipt = target("intermediates", "official-packs.json")
    if receipt.exists():
        _input(receipt)
        previous = _read_json(receipt)
        require(isinstance(previous, dict) and all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
                                                   for v in previous.values()), f"{receipt} 交接记录无效")
        # 只清理上次成功交付、此后未变的旧件，不能靠文件名推断归属。
        for key in pack_keys({"packs": list(previous)}):
            if key not in packs:
                old = target("packs", key + ".sypack")
                if old.exists() and old.stat().st_size <= sypack.MAX_BYTES and _digest(old) == previous[key]:
                    staged[old] = None
    current = {key: info["sha256"] for key, info in packs.items()}
    staged[receipt] = (json.dumps(current, indent=2) + "\n").encode("utf-8")
    publish_files(staged)


def prepare(release, build, lock=LOCK):
    require(lock.is_file(), f"请恢复应用仓的锁文件：{lock}")
    locked = _read_json(lock)
    require(isinstance(locked, dict), "official.lock.json 须为对象")
    build.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as temp:
        work = Path(temp)
        actual = _stage(release, work, locked)
        _check_packs(locked, actual)
        _install(release, build, work, actual["packs"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pin", help="维护者验收新一批成品并更新锁").add_argument("release", type=Path)
    receive = commands.add_parser("prepare", help="核对锁并安装整包和报告，不改锁")
    receive.add_argument("release", type=Path)
    receive.add_argument("build", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pin":
            pin(args.release)
            print(f"已锁定：{LOCK}")
        else:
            prepare(args.release, args.build)
            print(f"已核对随附包和报告：{args.build}")
    except (OSError, ValueError, BadZipFile, ImportError) as error:
        print(f"随附包交接失败：{error}", file=sys.stderr)
        print("请取得食品仓 build/release/ 的完整本地成品，放在应用根目录 official/，"
              "或将 SHIYUN_OFFICIAL 设为发布目录的绝对路径。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
