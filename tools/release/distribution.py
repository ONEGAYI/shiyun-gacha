"""在没有签名凭据的环境里核对版本和家庭包，准备独立附件。"""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import apk_size, creator_kit
else:
    import apk_size
    import creator_kit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/pack"))
import market_assets
from pack_list import locked_pack_keys, pack_keys

BUILD = ROOT / "app/build"
OUT = ROOT / "build/distribution"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
APP_ID = "com.suian.shiyungacha"
HISTORICAL_PACKS = ("base", "drinks-soups", "western")


def read_version(source):
    values = {}
    for row in source.splitlines():
        if not row.strip() or row.startswith("#"):
            continue
        key, sep, value = row.partition("=")
        if not sep or key not in {"versionCode", "versionName"} or key in values:
            raise ValueError("app/version.properties 只应各有一个 versionCode 和 versionName")
        values[key] = value
    name, code = values.get("versionName", ""), values.get("versionCode", "")
    if not re.fullmatch(VERSION, name):
        raise ValueError("versionName 应为 X.Y.Z")
    if not re.fullmatch(r"[1-9][0-9]*", code) or int(code) > 2_100_000_000:
        raise ValueError("Android versionCode 无效")
    return name, int(code)


def app_version():
    return read_version((ROOT / "app/version.properties").read_text(encoding="utf-8"))


def check_tag(root, tag, version, code):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True, encoding="utf-8").strip()

    if not re.fullmatch("v" + VERSION, tag) or tag != "v" + version:
        raise ValueError(f"标签必须与应用版本 v{version} 一致")
    commit = git("rev-parse", "HEAD")
    if git("rev-parse", "refs/tags/" + tag + "^{commit}") != commit:
        raise ValueError("标签不在本次构建的提交上")
    main = "refs/remotes/origin/main"
    if subprocess.run(["git", "merge-base", "--is-ancestor", commit, main], cwd=root).returncode:
        raise ValueError("正式版本必须来自 origin/main")
    # 标签可以补在旧提交上，因此须看整个远端主线，而不只是候选提交的祖先。
    for name in git("tag", "--merged", main, "--list", "v*.*.*").splitlines():
        if not re.fullmatch("v" + VERSION, name) or name == tag:
            continue
        if tuple(map(int, name[1:].split("."))) >= tuple(map(int, version.split("."))):
            raise ValueError(f"版本必须高于已发布的 {name}")
        _, previous = read_version(git("show", f"refs/tags/{name}:app/version.properties"))
        if code <= previous:
            raise ValueError(f"versionCode 须大于 {name} 的 {previous}")
    return commit


def check_badging(badging, version, code):
    package = re.search(r"^package: (.*)$", badging, re.M)
    fields = dict(re.findall(r"(\w+)='([^']*)'", package[1])) if package else {}
    if (fields.get("name") != APP_ID or fields.get("versionCode") != str(code)
            or fields.get("versionName") != version or "application-debuggable" in badging):
        raise ValueError("不是当前版本的正式家庭 APK，不能发布")


def check_embedded(apk, pack, slug="base", *, locked=None):
    # 此入口也可单独对照旧包；新键必须来自已核对的锁。
    pack_keys({"packs": [slug]})
    if slug not in (HISTORICAL_PACKS if locked is None else locked):
        raise ValueError(f"{pack.name}：不在官方包清单内")
    data = pack.read_bytes()
    with ZipFile(BytesIO(data)) as archive:
        metadata = json.loads(archive.read("manifest.json"))
    version = metadata.get("version")
    if (metadata.get("id") != f"@shiyun/{slug}"
            or not isinstance(version, str) or not re.fullmatch(VERSION, version)):
        raise ValueError(f"{pack.name}：官方包身份或版本不符")
    if metadata.get("dependencies"):
        raise ValueError(f"{pack.name}：官方包必须能单独安装")
    if locked is not None:
        record = locked.get(slug)
        # 清单按 JSON 类型比对，不能把 true 当作格式版本 1。
        if (not isinstance(record, dict)
                or json.dumps(record.get("manifest"), sort_keys=True) != json.dumps(metadata, sort_keys=True)
                or record.get("sha256") != hashlib.sha256(data).hexdigest()):
            raise ValueError(f"{pack.name}：清单或成品与 art/official.lock.json 不符")
    with ZipFile(apk) as app:
        key = f"assets/packs/{slug}.sypack"
        if app.namelist().count(key) != 1 or app.read(key) != data:
            raise ValueError(f"{pack.name} 必须与 APK 中唯一一份 {key} 完全相同")
    return version


def official_attachments(apk):
    """仅供整包版 APK 与原始附件对账，不参与市场版发版。"""
    lock = market_assets.read_json(ROOT / "art/official.lock.json")
    catalog = lock.get("catalog", {})
    if isinstance(catalog, dict) and "packs" not in catalog:
        # 旧锁没有声明清单，仍须恰好匹配当年的三包；显式空值或错项不能退回旧格式。
        lock["catalog"] = {**catalog, "packs": list(HISTORICAL_PACKS)}
    try:
        keys = locked_pack_keys(lock)
    except ValueError as error:
        raise ValueError(f"art/official.lock.json：{error}") from error
    packs = {slug: BUILD / f"packs/{slug}.sypack" for slug in keys}
    with ZipFile(apk) as app:
        bundled = {key for key in app.namelist() if key.startswith("assets/packs/") and key.endswith(".sypack")}
    unexpected = bundled - {f"assets/packs/{pack.name}" for pack in packs.values()}
    if unexpected:
        raise ValueError(f"APK 含未列入发行的资源包：{', '.join(sorted(unexpected))}")
    attachments = {}
    for slug, pack in packs.items():
        run("tools/pack/cli.py", "validate", pack)
        version = check_embedded(apk, pack, slug, locked=lock["packs"])
        attachments[pack] = f"shiyun-{slug}-{version}.sypack"
    return attachments


def check_market_apk(apk) -> int:
    """构建时已核对市场目录；交给 APK 签名前再按同一份锁检查最终 APK 的文件名和完整内容。"""
    lock = ROOT / "art/market.lock.json"
    prefix = "assets/market/"
    expected = {prefix + name: digest for name, digest in market_assets.read_lock(lock)["files"].items()}
    featured = sum(name.endswith(".sypack") for name in expected)
    with ZipFile(apk) as app:
        for item in app.infolist():
            name = item.filename
            if item.is_dir():
                continue
            if name.startswith(prefix):
                digest = expected.pop(name, None)
                if digest is None:
                    raise ValueError(f"APK 含重复或未锁定的市场文件：{name}")
                with app.open(item) as source:
                    if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                        raise ValueError(f"APK 中 {name} 与 {lock.name} 不符")
            elif apk_size.forbidden_food_asset(name):
                raise ValueError(f"APK 夹带旧包、旧素材或额外餐品：{name}")
    if expected:
        raise ValueError(f"APK 缺少 {lock.name} 中的文件：{', '.join(sorted(expected))}")
    return featured


def run(*args):
    subprocess.run([sys.executable, "-B", *args], cwd=ROOT, check=True)


def stage_kit(path):
    """沿用应用标签命名附件；版本和文件清单以独立制作套件为准。"""
    run("tools/release/creator_kit.py", "--output", path)
    expected = dict(creator_kit.contents())
    try:
        with ZipFile(path) as kit:
            if sorted(kit.namelist()) != sorted(expected):
                raise ValueError("开发者套件文件清单不符")
            for name, data in expected.items():
                if kit.read(name) != data:
                    raise ValueError(f"开发者套件内容不符：{name}")
    except BadZipFile as error:
        raise ValueError("开发者套件 ZIP 损坏") from error


def write_size_report(output):
    """只读本次暂存的未签名 APK；旁路报告不能交给签名或上传任务。"""
    reports = ROOT / "build/reports"
    if reports.resolve().is_relative_to(output.resolve()):
        print("警告：体积报告路径位于交付目录，已跳过写入", file=sys.stderr)
        return
    data = apk_size.report(output / "family-unsigned.apk")
    try:
        apk_size.write_json(data, reports / "apk-size.json")
        (reports / "apk-size.md").write_text(apk_size.markdown(data), encoding="utf-8", newline="\n")
    except OSError as error:
        print(f"警告：本次体积报告未完整写入，勿使用旧报告：{error}", file=sys.stderr)
    else:
        print(f"未签名 APK：{data['current']['apk_bytes']} B · build/reports/apk-size.md")


def stage(version, code, tag, *, output=None, repo=None):
    if output is None:
        output = OUT
    apk = BUILD / "outputs/apk/probe/app-probe-unsigned.apk"
    sdk = Path(os.environ["ANDROID_HOME"]) / "build-tools/36.0.0"
    ext = ".exe" if os.name == "nt" else ""
    subprocess.run([sdk / f"zipalign{ext}", "-c", "-P", "16", "4", apk], check=True)
    check_badging(subprocess.check_output([sdk / f"aapt{ext}", "dump", "badging", apk],
                                         encoding="utf-8", errors="replace"), version, code)
    # 制作套件会另起进程，交接时不能重读可能已被下次构建覆盖的 Gradle 产物。
    snapshot = apk.read_bytes()
    featured = check_market_apk(BytesIO(snapshot))
    output.mkdir(parents=True, exist_ok=False)
    kit = f"shiyun-pack-kit-v{version}.zip"
    stage_kit(output / kit)
    (output / "family-unsigned.apk").write_bytes(snapshot)
    if tag:
        notes = output / "notes.md"
        run("tools/release/notes.py", "extract", "--tag", tag, "--output", notes)
        if repo is None:
            repo = os.environ["GITHUB_REPOSITORY"]
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError("仓库名无效")
        with notes.open("a", encoding="utf-8", newline="\n") as stream:
            print("\n\n### 下载与安装\n", file=stream)
            print(f"- **手机安装**：只需 `shiyun-{tag}.apk`。首次启用餐品市场时提供 {featured} 道精选。"
                  "升级请直接覆盖安装，保留原有菜单和本地包。本地包里的菜不会自动转成市场餐品。", file=stream)
            print("- **添菜与更新**：在「餐品市场」按需选菜。网络不方便时，可请家人转发餐品来源的"
                  "离线目录 `shiyun-offline.zip`，在市场中导入，无需解压。断网重开也能用已存菜单抽取。", file=stream)
            print(f"- **制作自己的包**：解压 `{kit}`（套件版本 {creator_kit.SDK_VERSION}），从 README.md 开始。"
                  f"[在线开发指南](https://github.com/{repo}/blob/{tag}/docs/pack-developer.md)", file=stream)
    write_size_report(output)
    print(f"{APP_ID} {version} ({code}) · family-unsigned.apk · {kit}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "stage"])
    parser.add_argument("--tag", default="")
    args = parser.parse_args()
    version, code = app_version()
    if args.tag:
        check_tag(ROOT, args.tag, version, code)
    if args.command == "check":
        run("tools/release/notes.py", "check")
        if args.tag:
            run("tools/release/notes.py", "extract", "--tag", args.tag,
                "--output", ROOT / "build/changelog-preview.md")
    else:
        stage(version, code, args.tag)


if __name__ == "__main__":
    main()
