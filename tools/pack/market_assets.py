"""按签名目录锁定或验收 APK 随附的市场目录、缩略图和精选单菜。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zipfile import BadZipFile, ZipFile


LOCK = Path(__file__).resolve().parents[2] / "art/market.lock.json"
INDEX = "shiyun-index.json"
# 首版的交付数量，不是市场协议给发布者设置的限制。
FOODS, FEATURED = 77, 16
SLUG = r"[a-z0-9_-]{1,55}"  # 单菜包 ID 的 food- 和短 ID 合计最多 60 字符。
VERSION = r"(?:0|[1-9][0-9]{0,9})(?:\.(?:0|[1-9][0-9]{0,9})){2}"
THUMB = re.compile(rf"thumb-({SLUG})\.webp")
DISH = re.compile(rf"dish-({SLUG})-({VERSION})\.sypack")


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)


def read_json(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "重复字段")
        return obj

    try:
        obj = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{path.name}：{error}") from error
    require(isinstance(obj, dict) and type(obj.get("format")) is int and obj["format"] == 1,
            f"{path.name} 格式版本不符")
    return obj


def check_lock(lock, label):
    files = lock.get("files")
    require(lock.keys() == {"format", "fingerprint", "files"} and valid_digest(lock["fingerprint"])
            and isinstance(files, dict) and INDEX in files,
            f"{label} 缺少指纹或交付清单不符")
    for name, value in files.items():
        require(valid_digest(value), f"{label}：{name} 需要 SHA-256")
    thumbs = {m[1] for name in files if (m := THUMB.fullmatch(name))}
    dishes = {m[1] for name in files if (m := DISH.fullmatch(name))}
    require(len(files) == 1 + FOODS + FEATURED and len(thumbs) == FOODS
            and len(dishes) == FEATURED and dishes <= thumbs,
            f"{label} 应仅含目录、{FOODS} 张缩略图和 {FEATURED} 份精选")
    return lock


def read_lock(path=LOCK):
    """供打包和发行入口共用；只读锁不需要安装制片或签名依赖。"""
    return check_lock(read_json(path), path.name)


def check_dish(path, item):
    """随附的是可独立安装的单菜，不允许整包、覆盖包或其他餐品的分栏定义。"""
    import sypack

    def resource(key):
        require(key.startswith("shiyun:"), f"非官方定义：{key}")
        return "assets/" + key.replace(":", "/")

    try:
        manifest = sypack.validate(path)
        require(manifest["id"] == item["packId"] and manifest["version"] == item["version"]
                and not manifest.get("dependencies"), "单菜包 ID、版本或依赖不符")
        root = resource(item["id"]) + "/"
        with ZipFile(path) as archive:
            food = json.loads(archive.read(root + "food.json"))
            require(food["name"] == item["name"] and root + "preview.webp" in archive.namelist(),
                    "菜名不符或缺少图片签")
            tags = {resource(key) + ".json" for key in food.get("tags", [])}
            facets = {resource(json.loads(archive.read(tag))["facet"]) + ".json" for tag in tags}
            extra = {p for p in archive.namelist() if p.startswith("assets/") and not p.endswith("/")
                     and not p.startswith(root)}
            require(extra == tags | facets, "须且只能携带该菜用到的标签和分栏")
    except (BadZipFile, ValueError, KeyError) as error:
        raise ValueError(f"{path.name}：{error}") from error


def stage(release, work, locked=None):
    """先取快照再核对；构建只交付验过的副本，不回读可能已变化的来源。"""
    from market_publish import read_index, validate_payload
    from sypack import KiB, MiB, MAX_BYTES, check_image

    files = {}

    def receive(name, limit):
        if locked is not None:
            require(name in locked["files"], f"{name} 不在 {LOCK.name} 中")
        src, dst = release / name, work / name
        require(src.is_file() and not src.is_symlink(), f"缺少普通文件：{src}")
        require(0 < src.stat().st_size <= limit, f"{name} 为空或过大")
        shutil.copyfile(src, dst)
        with dst.open("rb") as data:
            files[name] = hashlib.file_digest(data, "sha256").hexdigest()
        if locked is not None:
            require(files[name] == locked["files"][name], f"{name} 与 {LOCK.name} 不符")
        return dst

    catalog, fingerprint = read_index(receive(INDEX, 2 * MiB))
    if locked is not None:
        require(fingerprint == locked["fingerprint"], f"{INDEX} 与 {LOCK.name} 的公钥指纹不符")
    validate_payload(catalog)
    foods = catalog["foods"]
    require(catalog["namespace"] == "shiyun" and len(foods) == FOODS
            and sum(item["featured"] for item in foods) == FEATURED,
            f"{INDEX} 需要 {FOODS} 道官方餐品，其中 {FEATURED} 道精选")
    for item in foods:
        # validate_payload 已核对固定版本 URL 末段与餐品的短 ID、版本完全一致。
        preview = item["preview"].rsplit("/", 1)[-1]
        image = receive(preview, 512 * KiB)
        require(files[preview] == item["previewSha256"], f"{preview} 与签名目录不符")
        try:
            check_image(preview, image.read_bytes())
        except ValueError as error:
            raise ValueError(f"{preview}：{error}") from error
        if item["featured"]:
            dish = item["url"].rsplit("/", 1)[-1]
            require(item["minFormat"] == 1, f"{dish} 与当前应用不兼容，不能随附")
            archive = receive(dish, MAX_BYTES)
            require(files[dish] == item["sha256"] and archive.stat().st_size == item["bytes"],
                    f"{dish} 与签名目录不符")
            check_dish(archive, item)
    return check_lock({"format": 1, "fingerprint": fingerprint, "files": files}, INDEX)


def pin(release, lock=LOCK):
    from handoff import publish_files

    with tempfile.TemporaryDirectory() as temp:
        candidate = stage(release, Path(temp))
    raw = json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    publish_files({lock: raw.encode("utf-8")})


def prepare(release, assets, lock=LOCK):
    from handoff import publish_files

    locked = read_lock(lock)
    target = assets / "market"
    require(not target.is_symlink() and not target.is_junction()
            and not target.resolve().is_relative_to(release.resolve())
            and not release.resolve().is_relative_to(target.resolve()),
            "market 构建目录须与发布输入分开，且不能是链接")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        files = stage(release, work, locked)["files"]
        delivery = {target / name: work / name for name in files}
        if target.exists():
            for old in target.iterdir():
                if old.name not in files:
                    # 清理早期试装遗留的构建输出，不读取或处理发布目录中的同名文件。
                    require(old.name == "legacy.json" or THUMB.fullmatch(old.name) or DISH.fullmatch(old.name),
                            f"精选目录存在未管理的文件：{old}，请改用独立的构建目录")
                    delivery[old] = None
        publish_files(delivery)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pin", help="验收市场成品并更新应用锁").add_argument("release", type=Path)
    build = commands.add_parser("prepare", help="核对应用锁并同步到 assets/market")
    build.add_argument("release", type=Path)
    build.add_argument("assets", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pin":
            pin(args.release)
            print(f"已锁定市场精选：{LOCK}")
        else:
            prepare(args.release, args.assets)
            print(f"已核对并同步市场精选：{args.assets / 'market'}")
    except (ValueError, OSError, ImportError) as error:
        print(f"市场交接失败：{error}", file=sys.stderr)
        print("请将锁定的目录、缩略图和精选单包放在 official/market/，"
              "或将 SHIYUN_OFFICIAL 设为该 market 目录的父目录。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
