"""把同一来源的完整资源包拆成可独立更新的单菜、签名目录和离线 ZIP。不联网。"""
import argparse
import base64
import filecmp
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

import sypack
from sypack import require


INDEX = "shiyun-index.json"
OFFLINE = "shiyun-offline.zip"
MAX_INDEX = 2 * sypack.MiB
MAX_OFFLINE = 512 * sypack.MiB
HEADER = ("namespace", "name", "author", "license", "description", "homepage", "revision")
FIELDS = {"id", "packId", "version", "name", "description", "theme", "categories", "tags", "aliases",
          "featured", "bytes", "sha256", "url", "preview", "previewSha256", "minFormat"}


def _encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode("utf-8")


def _object(raw):
    def unique(pairs):
        # 版本映射可列满 1024 道菜，不套用单包 JSON 的 128 个字段上限。
        obj = dict(pairs)
        require(len(obj) == len(pairs), "重复的 JSON 字段")
        return obj

    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    except RecursionError as error:
        raise ValueError("JSON 嵌套过深") from error
    require(isinstance(obj, dict), "需要 JSON 对象")
    return obj


def _der(key):
    require(isinstance(key, ec.EllipticCurvePublicKey) and isinstance(key.curve, ec.SECP256R1),
            "餐品目录需要 P-256 公钥")
    return key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def sign_index(payload: dict, key: ec.EllipticCurvePrivateKey) -> bytes:
    """签名覆盖 payload 的原始 UTF-8 字节，而非外层 JSON 或 Base64 文本。"""
    require(isinstance(key, ec.EllipticCurvePrivateKey), "请提供 P-256 私钥")
    der = _der(key.public_key())
    raw = _encode(payload)
    signature = key.sign(raw, ec.ECDSA(hashes.SHA256()))
    signed = _encode({"format": 1, "key": base64.b64encode(der).decode(),
                      "signature": base64.b64encode(signature).decode(),
                      "payload": base64.b64encode(raw).decode()})
    require(len(signed) <= MAX_INDEX, "签名目录超过 2 MiB")
    return signed


def _index_bytes(path):
    require(0 < path.stat().st_size <= MAX_INDEX, "签名目录为空或超过 2 MiB")
    return path.read_bytes()


def _verify(data):
    def decode(value):
        raw = base64.b64decode(value, validate=True)
        require(base64.b64encode(raw).decode() == value, "请使用标准 Base64")
        return raw

    wire = _object(data)
    keys = ("key", "signature", "payload")
    require(wire.keys() == {"format", *keys} and type(wire["format"]) is int and wire["format"] == 1
            and all(isinstance(wire[k], str) for k in keys), "签名目录格式错误")
    der, signature, raw = (decode(wire[k]) for k in keys)
    require(len(der) == 91 and 8 <= len(signature) <= 72, "P-256 公钥或签名长度错误")
    try:
        public = serialization.load_der_public_key(der)
        require(der == _der(public), "请使用标准 DER 公钥")
        public.verify(signature, raw, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, UnsupportedAlgorithm) as error:
        raise ValueError("餐品目录签名无效") from error
    return _object(raw), sha256(der).hexdigest()


def read_index(path: Path) -> tuple[dict, str]:
    """验证签名，返回 payload 和公钥指纹。调用者仍须与可信来源的指纹比对。"""
    return _verify(_index_bytes(path))


def _https(address, *, fixed=False):
    # 与手机一致：公开 HTTPS 域名，标准端口，路径无转义、点段、凭据或临时令牌。
    error = "需要公开 HTTPS 目录，不能包含账号、参数、片段或特殊路径"
    require(isinstance(address, str) and len(address) <= 2048, error)
    match = re.fullmatch(r"https://([a-z0-9.-]+)(?::443)?((?:/[a-z0-9._~-]+)*/?)", address, re.I | re.ASCII)
    require(match and len(match[1]) <= 253, error)
    host = match[1].lower().split(".")
    require(len(host) >= 2 and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", p) for p in host)
            and host[-1][0].isalpha() and host[-1] not in {"local", "localhost", "internal"}, error)
    parts = match[2].lower().split("/")
    require("." not in parts and ".." not in parts, error)
    require(not fixed or "latest" not in parts, "单菜与预览须使用固定地址，不能指向 latest")


def _description(value):
    require(isinstance(value, str) and len(value.encode("utf-16-le")) <= 8192, "description 最多 4096 字")


def _source(data):
    ns, revision = data["namespace"], data["revision"]
    require(isinstance(ns, str) and re.fullmatch(sypack.SEG, ns), "namespace 无效")
    require(type(revision) is int and 0 < revision < 2**63, "revision 须为正整数且不超过 2^63-1")
    for field in ("name", "author", "license"):
        sypack.label(data[field], field)
    _description(data["description"])
    if data["homepage"] != "":
        _https(data["homepage"])


def _version(slug, version):
    require(isinstance(slug, str) and re.fullmatch(r"[a-z0-9_-]{1,55}", slug), f"餐品短 ID 无效：{slug}")
    parts = sypack.version(version, slug)
    require(version == ".".join(map(str, parts)), f"{slug} 版本不能有前导零")
    return parts


def _filenames(slug, version):
    return {"url": f"dish-{slug}-{version}.sypack", "preview": f"thumb-{slug}.webp"}


def validate_payload(payload: dict) -> None:
    """核对手机市场协议 v1 的目录字段。签名、成品摘要及具体发行批次另行核对。"""
    require(isinstance(payload, dict) and payload.keys() == {*HEADER, "foods"}, "餐品目录字段不全或含未知字段")
    _source(payload)
    foods, ns = payload["foods"], payload["namespace"]
    require(isinstance(foods, list) and 1 <= len(foods) <= 1024, "目录须有 1 到 1024 道菜")
    seen = set()
    for item in foods:
        require(isinstance(item, dict) and item.keys() == FIELDS, "单菜字段不全或含未知字段")
        name, version = item["id"], item["version"]
        require(isinstance(name, str) and name.startswith(f"{ns}:food/") and name not in seen,
                f"餐品 ID 无效或重复：{name}")
        seen.add(name)
        slug = name.split("/", 1)[1]
        _version(slug, version)
        require(item["packId"] == f"@{ns}/food-{slug}", f"{name} 的包 ID 不符")
        for key in ("name", "theme"):
            sypack.label(item[key], key)
        _description(item["description"])
        for key in ("categories", "tags", "aliases"):
            sypack.labels(item[key], key)
        require(type(item["bytes"]) is int and 0 < item["bytes"] <= sypack.MAX_BYTES, f"{name} 体积无效")
        require(type(item["featured"]) is bool, f"{name} 的 featured 需要布尔值")
        require(type(item["minFormat"]) is int and 0 < item["minFormat"] <= 2147483647, f"{name} 格式无效")
        for key in ("sha256", "previewSha256"):
            require(isinstance(item[key], str) and re.fullmatch("[a-f0-9]{64}", item[key]), f"{name} {key} 无效")
        for key, file in _filenames(slug, version).items():
            if item[key] != file:
                _https(item[key], fixed=True)
                require(item[key].endswith("/" + file), f"{name} {key} 应指向 {file}")


def _plan(metadata):
    require(isinstance(metadata, dict) and metadata.keys() == {*HEADER, "themes", "featured", "versions"},
            "目录须包含来源、主题、精选及每道菜的版本，格式见 MARKET.md")
    _source(metadata)
    versions = metadata["versions"]
    require(isinstance(versions, dict) and 1 <= len(versions) <= 1024, "versions 须列出 1 到 1024 道菜")
    for slug, version in versions.items():
        _version(slug, version)
    themes = {}
    require(isinstance(metadata["themes"], dict), "themes 需要主题到餐品短 ID 列表的映射")
    for theme, slugs in metadata["themes"].items():
        sypack.label(theme, "主题")
        require(isinstance(slugs, list) and slugs, f"主题 {theme} 需要餐品短 ID 列表")
        for slug in slugs:
            require(isinstance(slug, str) and slug not in themes, f"主题内餐品无效或重复：{slug}")
            themes[slug] = theme
    require(themes.keys() == versions.keys(), "主题和版本应包含相同的餐品短 ID")
    featured = metadata["featured"]
    require(isinstance(featured, list) and all(isinstance(s, str) and s in themes for s in featured)
            and len(set(featured)) == len(featured), "精选中含未知或重复餐品")
    return themes


def _ingredients(packs, stage, ns):
    """先校验同一批快照。标签可来自同一来源的另一包，拆分时必须把定义一起带上。"""
    foods, labels = {}, {}
    for i, pack in enumerate(packs):
        require(pack.is_file() and not pack.is_symlink() and pack.stat().st_size <= sypack.MAX_BYTES,
                f"{pack}：请输入不超过 128 MiB 的普通资源包")
        path = stage / f"source-{i}.sypack"
        shutil.copyfile(pack, path)
        manifest = sypack.validate(path)
        require(manifest["id"].startswith(f"@{ns}/") and not manifest.get("dependencies"),
                f"{pack.name} 必须属于 {ns} 且无依赖")
        with ZipFile(path) as source:
            folders = {}
            for name in source.namelist():
                if name.endswith("/") or not name.startswith("assets/"):
                    continue
                _, scope, kind, rest = name.split("/", 3)
                require(scope == ns and kind != "bindings", f"只支持本来源餐品、分栏和标签：{name}")
                if kind == "food":
                    folders.setdefault(rest.split("/")[0], []).append(name)
                else:
                    data = source.read(name)
                    require(labels.setdefault(name, data) == data, f"同名定义冲突：{name}")
            for slug, names in folders.items():
                require(slug not in foods, f"重复餐品：{slug}")
                prefix = f"assets/{ns}/food/{slug}/"
                require(all(prefix + f in names for f in ("food.json", "preview.webp")),
                        f"{slug} 需提供自己的 food.json 和 preview.webp")
                foods[slug] = path, manifest, names
    return foods, labels


def _thumbnail(data):
    from PIL import Image

    with Image.open(BytesIO(data)) as image:
        if max(image.size) <= 256 and len(data) <= 512 * sypack.KiB:
            return data
        image.thumbnail((256, 256), Image.Resampling.LANCZOS)
        out = BytesIO()
        image.save(out, "WEBP", lossless=True)
        return out.getvalue()


def _write(archive, name, data, *, compress=False):
    # 与 sypack.build 一致，排除宿主、文件时间和权限对单菜版本的影响。
    entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    if compress:
        entry.compress_type = ZIP_DEFLATED
    archive.writestr(entry, data)


def _dish(stage, original, labels, ns, slug, version):
    path, manifest, names = original
    prefix = f"assets/{ns}/food/{slug}/"
    with ZipFile(path) as source:
        files = {name: source.read(name) for name in names}
        if "LICENSE" in source.namelist():
            files["LICENSE"] = source.read("LICENSE")

    food = _object(files[prefix + "food.json"])
    tags = []
    for tag in food.get("tags", []):
        name = "assets/" + tag.replace(":", "/") + ".json"
        require(name in labels, f"{slug} 缺少标签定义：{tag}")
        files[name] = labels[name]
        definition = _object(files[name])
        tags.append(definition["name"])
        facet = "assets/" + definition["facet"].replace(":", "/") + ".json"
        require(facet in labels, f"{slug} 缺少分栏定义：{facet}")
        files[facet] = labels[facet]

    pack_id = f"@{ns}/food-{slug}"
    single = {k: manifest[k] for k in ("format", "authors", "license", "homepage", "minEngineVersion")
              if k in manifest}
    single.update(id=pack_id, version=version, name=food["name"])
    layouts = {k: v for k, v in manifest.get("textureLayouts", {}).items() if k in files}
    if layouts:
        single["textureLayouts"] = layouts
    filenames = _filenames(slug, version)
    dish = stage / filenames["url"]
    with ZipFile(dish, "w") as archive:
        _write(archive, "manifest.json", _encode(single), compress=True)
        for name, data in sorted(files.items()):
            _write(archive, name, data, compress=True)
    sypack.validate(dish)
    thumb = stage / filenames["preview"]
    thumb.write_bytes(_thumbnail(files[prefix + "preview.webp"]))
    return {
        "id": f"{ns}:food/{slug}", "packId": pack_id, "version": version, "name": food["name"],
        "description": food.get("description", ""), "categories": food.get("categories", []),
        "aliases": food.get("aliases", []), "tags": tags, "minFormat": 1,
        "bytes": dish.stat().st_size, "url": dish.name, "sha256": sha256(dish.read_bytes()).hexdigest(),
        "preview": thumb.name, "previewSha256": sha256(thumb.read_bytes()).hexdigest(),
    }


def _release(payload, key, previous, current):
    """发布目录必须向前走；未变的附件沿用已签名的固定地址，不随主题或批次重新上传。"""
    history = {}
    signer = sha256(_der(key.public_key())).hexdigest()
    for path in dict.fromkeys([previous, current if current.exists() else None]):
        if path is None:
            continue
        signed = _index_bytes(path)
        old, fingerprint = _verify(signed)
        validate_payload(old)
        require(old["namespace"] == payload["namespace"] and signer == fingerprint,
                f"{path} 与本次发布来源或签名密钥不一致")
        revision = old["revision"]
        require(payload["revision"] >= revision, "目录 revision 不能倒退")
        require(revision not in history or old == history[revision][0], "同一 revision 的两份历史目录有冲突")
        history[revision] = old, signed
    if not history:
        return sign_index(payload, key)

    # 先确定最新一批的地址，再按所有已知历史检查版本。不要签名后又被另一份旧目录改写。
    latest, signed = history[max(history)]
    by_id = {item["id"]: item for item in payload["foods"]}
    for last in latest["foods"]:
        item = by_id.get(last["id"])
        if item:
            for digest, url in (("sha256", "url"), ("previewSha256", "preview")):
                if "/" in last[url] and last[digest] == item[digest]:
                    item[url] = last[url]
    for old, _ in history.values():
        for last in old["foods"]:
            name = last["id"]
            item = by_id.get(name)
            if item is None:
                continue
            require(sypack.version(item["version"], name) >= sypack.version(last["version"], name),
                    f"{name} 版本不能倒退")
            if item["version"] == last["version"]:
                require((item["sha256"], item["previewSha256"]) == (last["sha256"], last["previewSha256"]),
                        f"{name} 同版本内容有变，请提升单菜版本")
            if "/" in last["preview"] and last["preview"] == item["preview"]:
                require(last["previewSha256"] == item["previewSha256"], f"{name} 缩略图有变，请使用新固定地址")
    if payload["revision"] == latest["revision"]:
        require(payload == latest, "目录内容有变，请提升 revision")
        return signed
    return sign_index(payload, key)


def publish(packs: list[Path], metadata: dict, out: Path, key: ec.EllipticCurvePrivateKey, *,
            base_url: str = "", previous: Path | None = None) -> dict:
    """从所有在售餐品的源包生成一批完整交付物，返回签过名的目录内容。"""
    from handoff import publish_files

    themes = _plan(metadata)
    require(isinstance(key, ec.EllipticCurvePrivateKey), "请提供 P-256 私钥")
    targets = {INDEX, OFFLINE}
    for slug, version in metadata["versions"].items():
        targets.update(_filenames(slug, version).values())
    require(not {pack.resolve() for pack in packs}.intersection((out / name).resolve() for name in targets),
            "发布目录中的输出不能覆盖输入包")
    if base_url != "":
        _https(base_url, fixed=True)
        base_url = base_url.rstrip("/") + "/"
    payload = {k: metadata[k] for k in HEADER}
    payload["foods"] = []
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)
        foods, labels = _ingredients(packs, stage, metadata["namespace"])
        require(foods.keys() == themes.keys(), f"目录与包中的餐品不一致：{sorted(foods.keys() ^ themes.keys())}")
        files = {}
        total = 0
        for slug, theme in themes.items():
            entry = _dish(stage, foods[slug], labels, metadata["namespace"], slug, metadata["versions"][slug])
            entry.update(theme=theme, featured=slug in metadata["featured"])
            payload["foods"].append(entry)
            for field in ("url", "preview"):
                name = entry[field]
                files[out / name] = stage / name
                total += (stage / name).stat().st_size
                entry[field] = base_url + name
            require(total <= MAX_OFFLINE, "离线包超过 512 MiB")
        validate_payload(payload)
        signed = _release(payload, key, previous, out / INDEX)
        # 已下架的历史附件可能还在本地，但不再列入最新索引。它的版本仍不能被复用。
        for target, source in files.items():
            if target.suffix == ".sypack" and target.exists():
                require(not target.is_symlink() and filecmp.cmp(target, source, shallow=False),
                        f"同名单菜包 {target.name} 内容不同，请提升单菜版本")
        with ZipFile(stage / OFFLINE, "w") as offline:
            _write(offline, INDEX, signed)
            for path in files.values():
                _write(offline, path.name, path.read_bytes())
        require((stage / OFFLINE).stat().st_size <= MAX_OFFLINE, "离线包超过 512 MiB")
        publish_files({**files, out / OFFLINE: stage / OFFLINE, out / INDEX: signed})
    return payload


def _private_key(path):
    if path is None:
        return ec.generate_private_key(ec.SECP256R1())
    pem = path.read_bytes()
    password = None
    if b"ENCRYPTED" in pem:
        from getpass import getpass

        require(sys.stdin.isatty(), "加密私钥请在交互终端中输入口令")
        password = getpass("私钥口令：").encode()
    try:
        return serialization.load_pem_private_key(pem, password)
    except (TypeError, ValueError, UnsupportedAlgorithm) as error:
        raise ValueError("无法读取 P-256 私钥，请核对 PEM 文件和口令") from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packs", type=Path, nargs="+", help="同一来源的完整 .sypack 列表")
    parser.add_argument("--metadata", type=Path, required=True, help="市场来源、主题及版本 JSON")
    parser.add_argument("--out", type=Path, required=True, help="公开交付目录")
    parser.add_argument("--base-url", default="", help="本次新增附件的固定 HTTPS 目录（默认相对文件名）")
    parser.add_argument("--previous", type=Path, help="上次发布的 shiyun-index.json")
    signing = parser.add_mutually_exclusive_group(required=True)
    signing.add_argument("--key", type=Path, help="交付目录之外的 P-256 私钥 PEM 文件")
    signing.add_argument("--demo", action="store_true", help="仅试做：使用一次性内存密钥")
    args = parser.parse_args()
    try:
        require(args.key is None or not args.key.resolve().is_relative_to(args.out.resolve()),
                "请把私钥保存在公开交付目录之外")
        metadata = _object(args.metadata.read_bytes().removeprefix(b"\xef\xbb\xbf"))
        key = _private_key(args.key)
        payload = publish(args.packs, metadata, args.out, key, base_url=args.base_url, previous=args.previous)
    except (ValueError, OSError, BadZipFile) as error:
        parser.error(str(error))
    if args.demo:
        print("仅供试做：本次使用临时密钥，不能延续这个来源的更新。")
    print(f"{payload['name']} · 第 {payload['revision']} 版 · {len(payload['foods'])} 道餐品")
    print("来源公钥指纹：" + sha256(_der(key.public_key())).hexdigest())
    print(f"签名目录：{args.out / INDEX}\n离线包：{args.out / OFFLINE}")


if __name__ == "__main__":
    main()
