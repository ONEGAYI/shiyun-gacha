"""读取已有家庭版 APK 的 ZIP 目录，按包内实际字节计量。"""
import argparse
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile


MIB = 1024 ** 2
BUDGET_BYTES = 80 * MIB
SCENES = {"sparrow": "早餐 · 早雀打滑", "noon": "午餐 · 一匙载舟", "fold": "晚餐 · 折夜成席"}
GROUPS = {
    "dex": "DEX",
    "native": "原生库",
    "market": "餐品市场",
    "base_pack": "食运家常基础包",
    "drinks_soups_pack": "饮品与汤主题包",
    "western_pack": "西餐主题包",
    "other_packs": "其他整包",
    **SCENES,
    "stage": "舞台与材质",
    "screening": "旧审片与散装食器",
    "v1_signing": "JAR 签名文件",
    "other": "其他",
}
PARTS = {scene: ("scene", "audio", "frames") for scene in SCENES}
PARTS["fold"] += ("cover",)
PARTS["stage"] = ("home", "legacy")
PARTS["market"] = ("featured", "previews", "index", "unexpected")
PART_NAMES = {"scene": "场景与轨道", "audio": "音轨", "frames": "整屏序列帧",
              "featured": "精选单菜", "previews": "缩略图", "index": "市场目录",
              "unexpected": "其他市场文件",
              "cover": "旧遮罩 cover.bin", "home": "首页街景与材质", "legacy": "旧舞台与材质"}
HOME_MATERIALS = {f"assets/materials/{name}.filamat"
                  for name in ("black", "breath", "canal", "passage", "vessel")}


def classify(path):
    if re.fullmatch(r"classes[0-9]*\.dex", path):
        return "dex", None
    if match := re.fullmatch(r"lib/([^/]+)/[^/]+\.so", path):
        return "native", match[1]
    if path.startswith("assets/market/"):
        name = path.removeprefix("assets/market/")
        if re.fullmatch(r"dish-[a-z0-9_-]+-[0-9]+\.[0-9]+\.[0-9]+\.sypack", name):
            return "market", "featured"
        if re.fullmatch(r"thumb-[a-z0-9_-]+\.webp", name):
            return "market", "previews"
        return "market", "index" if name == "shiyun-index.json" else "unexpected"
    # 旧报告的三行和 JSON 键保持不变，其余整包按 APK 中的文件名对账，不依赖当前锁。
    if path == "assets/packs/base.sypack":
        return "base_pack", None
    if path == "assets/packs/drinks-soups.sypack":
        return "drinks_soups_pack", None
    if path == "assets/packs/western.sypack":
        return "western_pack", None
    if path.startswith("assets/packs/") and path.lower().endswith(".sypack"):
        return "other_packs", path.removeprefix("assets/packs/")
    if path.startswith(("assets/stage/", "assets/materials/")):
        # 早餐摊位的 hero 在 market/ 之外；grain 是三个摊位共用的噪声纹理。
        home = (path.startswith("assets/stage/market/") or path in HOME_MATERIALS or
                path in ("assets/stage/assets.glb", "assets/stage/grain.rgba"))
        return "stage", "home" if home else "legacy"
    if (path.startswith(("assets/animatic/", "assets/triptych/", "assets/feast/mesh/",
                         "assets/feast/catalog/")) or path in ("res/raw/plunge.ogg", "res/raw/board_mix.ogg")):
        return "screening", None
    root, _, tail = path.partition("/")
    scene, _, asset = tail.partition("/")
    if root == "assets" and scene in SCENES and asset:
        if asset.startswith("frames/"):
            return scene, "frames"
        if path == "assets/fold/cover.bin":
            return scene, "cover"
        if asset.lower().endswith((".ogg", ".wav", ".m4a", ".mp3", ".aac", ".flac")):
            return scene, "audio"
        return scene, "scene"
    if re.fullmatch(r"META-INF/(MANIFEST\.MF|[^/]+\.(SF|RSA|DSA|EC))", path, re.I):
        return "v1_signing", None
    return "other", None


def forbidden_food_asset(path):
    """发行门禁与体积诊断共用；入选清单及内容另由发行流程核对。"""
    return (path.startswith(("assets/packs/", "assets/legacy/"))
            or path.rsplit("/", 1)[-1].lower() == "shiyun-offline.zip"
            or (path.lower().endswith(".sypack") and not path.startswith("assets/market/")))


def issue(path, group, part):
    if forbidden_food_asset(path):
        return "legacy"
    if group == "market" and part == "unexpected":
        return "market"
    if group in SCENES and part in ("frames", "cover"):
        return part
    if group == "screening" or (group == "stage" and part == "legacy"):
        return "legacy"
    if path.lower().endswith((".mp4", ".m4v", ".webm", ".mkv", ".mov", ".3gp", ".avi")):
        return "video"
    return None


def empty():
    return {"count": 0, "stored_bytes": 0, "raw_bytes": 0}


def accumulate(total, info):
    total["count"] += 1
    total["stored_bytes"] += info.compress_size
    total["raw_bytes"] += info.file_size


def measure(apk: Path):
    entries = []
    groups = {name: empty() for name in GROUPS}
    for name, parts in PARTS.items():
        groups[name]["parts"] = {part: empty() for part in parts}
    with ZipFile(apk) as archive:
        # 按目录记录逐条计量，不能按路径建字典：同名条目也会各占一份空间。
        for info in archive.infolist():
            group, part = ("other", None) if info.is_dir() else classify(info.filename)
            entries.append({"path": info.filename, "group": group, "part": part,
                            "issue": issue(info.filename, group, part),
                            "stored_bytes": info.compress_size, "raw_bytes": info.file_size})
            accumulate(groups[group], info)
            if part:
                parts = groups[group].setdefault("parts", {})
                accumulate(parts.setdefault(part, empty()), info)
    size = apk.stat().st_size
    stored = sum(group["stored_bytes"] for group in groups.values())
    if stored > size:
        raise BadZipFile(f"{apk.name}：ZIP 条目储存总量超过整个文件大小")
    return {"apk": apk.name, "apk_bytes": size, "count": len(entries), "stored_bytes": stored,
            "raw_bytes": sum(group["raw_bytes"] for group in groups.values()),
            "issue_count": sum(e["issue"] is not None for e in entries),
            "overhead_bytes": size - stored, "groups": groups, "entries": entries}


def report(apk, baseline=None):
    current = measure(apk)
    data = {"budget_bytes": BUDGET_BYTES, "current": current,
            "passed": current["apk_bytes"] <= BUDGET_BYTES and current["issue_count"] == 0}
    if baseline:
        data["baseline"] = measure(baseline)
        data["delta_bytes"] = current["apk_bytes"] - data["baseline"]["apk_bytes"]
    return data


def residues(snapshot):
    # 旧版两段各有 300 张图。正文按目录汇总，JSON 仍保留每张图。
    for key in SCENES:
        frames = snapshot["groups"][key]["parts"]["frames"]
        if frames["count"]:
            yield f"- assets/{key}/frames/：{frames['count']} 项，{frames['stored_bytes']} B"
    files = (entry for entry in snapshot["entries"] if entry["issue"] not in (None, "frames"))
    for entry in sorted(files, key=lambda e: e["stored_bytes"], reverse=True):
        yield f"- {entry['path']}：{entry['stored_bytes']} B"


def markdown(data):
    current = data["current"]
    previous = data.get("baseline")
    size = current["apk_bytes"]
    margin = data["budget_bytes"] - size
    balance = f"余量 {margin} B" if margin >= 0 else f"超出 {-margin} B"
    lines = ["# 家庭版 APK 体积", "",
             f"候选 {current['apk']}：{size} B（{size / MIB:.2f} MiB）。"
             f"预算 {data['budget_bytes'] / MIB:g} MiB，{balance}。候选禁带路径：{current['issue_count']} 项。"]
    if previous:
        before = previous["apk_bytes"]
        change = data["delta_bytes"]
        lines += ["", f"基线 {previous['apk']}：{before} B（{before / MIB:.2f} MiB）。"
                  f"净变化 {change:+d} B（{change / MIB:+.2f} MiB，候选减基线）。"]
    lines += ["", "子项已计入上一级。1 MiB = 1,048,576 B。", "",
              "| 分类 | 条目 | 包内 B | 包内 MiB | 压缩前 B |" + (" 基线条目 | 基线包内 B | 差额 B |" if previous else ""),
              "|---|" + "---:|" * (7 if previous else 4)]

    def row(label, now, old):
        n = now["stored_bytes"]
        line = f"| {label} | {now.get('count', '-')} | {n} | {n / MIB:.2f} | {now.get('raw_bytes', '-')} |"
        if previous:
            b = old["stored_bytes"]
            line += f" {old.get('count', '-')} | {b} | {n - b:+d} |"
        lines.append(line)

    for key, label in GROUPS.items():
        now = current["groups"][key]
        old = previous["groups"][key] if previous else {}
        row(label, now, old)
        parts, was = now.get("parts", {}), old.get("parts", {})
        for part in PARTS.get(key, sorted(parts.keys() | was.keys())):
            name = PART_NAMES.get(part, part)
            row("· " + name, parts.get(part, empty()), was.get(part, empty()))
    row("条目小计", current, previous)
    for key, label in [("overhead_bytes", "ZIP 结构、对齐与签名块"), ("apk_bytes", "APK 合计")]:
        row(label, {"stored_bytes": current[key]}, {"stored_bytes": previous[key]} if previous else {})
    if current["issue_count"]:
        lines += ["", "## 候选残留明细", "", *residues(current)]
    if previous and previous["issue_count"]:
        lines += ["", f"## 基线禁带路径：{previous['issue_count']} 项（仅对照）", "", *residues(previous)]
    return "\n".join(lines) + "\n"


def write_json(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("apk", type=Path, help="待测 APK")
    parser.add_argument("--baseline", type=Path, help="对照用的旧 APK")
    parser.add_argument("--json", type=Path, help="另存含逐条明细的 JSON")
    parser.add_argument("--check", action="store_true", help="候选超过 80 MiB 或有禁带路径时返回 1")
    args = parser.parse_args(argv)
    try:
        data = report(args.apk, args.baseline)
        if args.json:
            if args.json.exists() and (args.json.samefile(args.apk) or
                                       (args.baseline and args.json.samefile(args.baseline))):
                parser.error("JSON 输出不能覆盖待测或基线 APK")
            write_json(data, args.json)
    except (BadZipFile, OSError) as error:
        parser.error(str(error))
    print(markdown(data), end="")
    return int(args.check and not data["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
