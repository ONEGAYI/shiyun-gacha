"""作者端与手机约定相同的 ZIP 布局和配额。只读白名单里的普通文件，不执行项目代码。"""
from io import BytesIO
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import unicodedata
import zipfile
import zlib


KiB = 1024
MiB = KiB * KiB
MAX_BYTES = 128 * MiB
MAX_ENTRIES = 1024
MAX_EDGE = 2048
ENGINE = (1, 0, 0)
SEG = r"[a-z0-9_-]{1,60}"
PACKAGE = rf"@{SEG}/{SEG}"
FOOD = rf"assets/{SEG}/food/{SEG}/"
ATTACHMENT = rf"(?:preview\.webp|lettering\.png|textures/{SEG}\.png)"
LABEL_KIND = r"facet|tag|bindings"
LABEL = rf"assets/{SEG}/({LABEL_KIND})/{SEG}\.json"
DIRECTORY = rf"assets/(?:{SEG}/(?:(?:{LABEL_KIND})/|food/(?:{SEG}/(?:textures/)?)?)?)?"


def require(valid, message):
    if not valid:
        raise ValueError(message)


def limit(path):
    if path == "manifest.json" or re.fullmatch(FOOD + r"food\.json", path) or re.fullmatch(LABEL, path):
        return 64 * KiB
    if path == "LICENSE":
        return 256 * KiB
    if re.fullmatch(FOOD + r"model\.tray", path):
        return 9 * MiB
    if path == "icon.png" or re.fullmatch(FOOD + ATTACHMENT, path):
        return 4 * MiB
    raise ValueError("不支持的文件或路径，请检查目录层级和小写 ID")


def unique(pairs):
    fields = {}
    for key, value in pairs:
        require(key not in fields, f"重复字段 {key}")
        fields[key] = value
    require(len(fields) <= 128, "一个对象最多 128 项")
    return fields


def label(value, field):
    require(isinstance(value, str) and len(value.encode("utf-16-le")) <= 512 and
            value == value.strip() and not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ufffe\uffff]", value) and
            any(unicodedata.category(c)[0] in "LNPS" for c in value), f"{field} 需要可见单行文字（最多 256 字）")


def labels(values, field):
    require(isinstance(values, list) and len(values) <= 512, f"{field} 需要字符串数组（最多 512 项）")
    for value in values:
        label(value, field)


def version(value, field):
    require(isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}(\.[0-9]{1,10}){2}", value),
            f"{field} 请使用三段版本号，如 1.0.0")
    parts = tuple(map(int, value.split(".")))
    require(max(parts) <= 2147483647, f"{field} 版本号过大")
    return parts


def check_label(kind, obj):
    if kind == "bindings":
        for tag, foods in obj.items():
            require(re.fullmatch(rf"{SEG}:tag/{SEG}", tag), f"{tag} 需要完整的标签 ID")
            labels(foods, tag)
            for food in foods:
                require(re.fullmatch(rf"{SEG}:food/{SEG}", food), f"{tag} 需要完整的餐品 ID")
        return
    label(obj.get("name"), "name")
    fields = {"name"}
    if kind == "tag":
        fields.add("facet")
        require(isinstance(obj.get("facet"), str) and re.fullmatch(rf"{SEG}:facet/{SEG}", obj["facet"]),
                "facet 需要完整的维度 ID")
    for key in obj.keys() - fields:
        raise ValueError(f"未知字段 {key}")


def check_json(path, data):
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    require(isinstance(obj, dict), "需要 JSON 对象")
    if asset := re.fullmatch(LABEL, path):
        check_label(asset[1], obj)
        return obj
    fields = {"name", "description"}
    if path == "manifest.json":
        fields.update(("id", "format", "version", "authors", "license", "homepage",
                       "minEngineVersion", "dependencies", "textureLayouts"))
        require(type(obj.get("format")) is int and obj["format"] == 1, "仅支持整数 format: 1")
        require(isinstance(obj.get("id"), str) and re.fullmatch(PACKAGE, obj["id"]), "id 请使用 @scope/package")
        version(obj.get("version"), "version")
        labels(obj.get("authors"), "authors")
        require(obj["authors"], "authors 至少需要一位作者")
        for key in ("license", "homepage"):
            if key in obj:
                label(obj[key], key)
        if "minEngineVersion" in obj:
            require(version(obj["minEngineVersion"], "minEngineVersion") <= ENGINE,
                    "minEngineVersion 过高，请升级资源引擎")
        deps = obj.get("dependencies", {})
        require(isinstance(deps, dict), "dependencies 需要包 ID 到最低版本的映射")
        for key, value in deps.items():
            require(re.fullmatch(PACKAGE, key), f"dependencies：非法包 ID {key}")
            version(value, key)
        layouts = obj.get("textureLayouts", {})
        require(isinstance(layouts, dict), "textureLayouts 需要贴图路径到布局的映射")
        for key, layout in layouts.items():
            require(re.fullmatch(FOOD + rf"textures/{SEG}\.png", key),
                    f"textureLayouts：{key} 请使用本包 textures 下 PNG 的完整路径")
            require(isinstance(layout, str) and layout and layout == layout.strip() and
                    not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]", layout) and
                    len(layout.encode()) <= 255,
                    f"textureLayouts：{key} 需要非空单行布局（最多 255 个 UTF-8 字节）")
    else:
        for key in ("aliases", "categories", "tags"):
            labels(obj.get(key, []), key)
            fields.add(key)
        for tag in obj.get("tags", []):
            require(re.fullmatch(rf"{SEG}:tag/{SEG}", tag), "tags 需要完整的标签 ID")
    label(obj.get("name"), "name")
    if "description" in obj:
        require(isinstance(obj["description"], str), "description 需要字符串")
        obj["description"].encode()
    for key in obj.keys() - fields:
        raise ValueError(f"未知字段 {key}")
    return obj


def check_image(path, data):
    try:
        from PIL import Image
    except ImportError:
        raise ValueError("含图片时请先安装 Pillow（见 tools/art/requirements.txt）")
    fmt = "WEBP" if path.endswith(".webp") else "PNG"
    if fmt == "WEBP":
        require(data[:4] == b"RIFF" and int.from_bytes(data[4:8], "little") + 8 == len(data), "WebP 长度不符")
    try:
        with Image.open(BytesIO(data), formats=[fmt]) as image:
            require(max(image.size) <= MAX_EDGE and not image.is_animated, "请用边长不超过 2048 的静态图片")
            image.verify()
        with Image.open(BytesIO(data), formats=[fmt]) as image:
            image.load()
    except (OSError, Image.DecompressionBombError, SyntaxError, EOFError):
        raise ValueError(f"请提供完整的 {fmt} 图片")


def inspect(entries, models=None):
    manifest = None
    seen = set()
    total = 0
    json_size = 0
    for path, size, read in entries:
        try:
            require(path not in seen, "重复路径")
            seen.add(path)
            require(len(seen) <= MAX_ENTRIES, "条目超过 1024")
            if re.fullmatch(DIRECTORY, path):
                require(size == 0 and not read(), "目录不能包含数据")
                continue
            budget = limit(path)
            require(0 < size <= budget, f"文件应非空且不超过 {budget // KiB} KiB")
            total += size
            require(total <= MAX_BYTES, "解压后总大小不能超过 128 MiB")
            data = read()
            require(len(data) == size, "长度不符")
            if path.endswith(".json"):
                json_size += size
                require(json_size <= 4 * MiB, "JSON 合计超过 4 MiB，请拆分资源包")
                obj = check_json(path, data)
                if path == "manifest.json":
                    manifest = obj
            elif path == "LICENSE":
                data.decode("utf-8")
            elif path.endswith(".tray"):
                import tray_model
                slots = tray_model.validate(data)
                if models is not None:
                    models[path] = slots
            else:
                check_image(path, data)
        except (ValueError, OSError, RecursionError, zipfile.BadZipFile, zlib.error, EOFError) as e:
            raise ValueError(f"{path}：{e}") from e
    require(manifest is not None, "根目录缺少 manifest.json")
    for path in manifest.get("textureLayouts", {}):
        require(path in seen, f"manifest.json：textureLayouts：本包缺少 {path}")
    return manifest


def files(root):
    for base, dirs, names in os.walk(root, onerror=fail):
        dirs.sort()  # os.walk 下一层也须按固定顺序进入，不能只对检查用的列表排序。
        for name in dirs + names:
            path = Path(base) / name
            require(not path.is_symlink() and not path.is_junction(), f"{path}：不能使用链接")
        for name in sorted(names):
            path = Path(base) / name
            require(path.is_file(), f"{path}：需要普通文件")
            yield path.relative_to(root).as_posix(), path.stat().st_size, path.read_bytes


def fail(error):
    raise error


def entries(archive, raw, count, end):
    require(len(archive.infolist()) == count, "ZIP 目录数量不符")
    pos = 0
    for item in sorted(archive.infolist(), key=lambda entry: entry.header_offset):
        name = item.orig_filename
        require(name == item.filename and item.compress_type in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED)
                and not item.flag_bits & 1 and item.external_attr >> 28 != 10,
                f"{name}：请使用未加密、无链接、路径以 / 分隔的普通 ZIP")
        # ZipFile 读取时信任目录中的 CRC；手机顺序读取还要核对本地头及可选的数据描述符。
        error = f"{name}：ZIP 本地头和目录不符，请重新打包"
        require(pos == item.header_offset and pos + 30 <= end, error)
        raw.seek(pos)
        tag, flags, method, crc, size, unpacked, n, extra = struct.unpack("<4s2xHH4xIIIHH", raw.read(30))
        require(tag == b"PK\x03\x04" and (flags, method) == (item.flag_bits, item.compress_type), error)
        pos += 30 + n + extra + item.compress_size
        if flags & 8:
            require(pos + 12 <= end, error)
            raw.seek(pos)
            if raw.read(4) == b"PK\x07\x08":
                pos += 4
            raw.seek(pos)
            crc, size, unpacked = struct.unpack("<III", raw.read(12))
            pos += 12
        require((crc, size, unpacked) == (item.CRC, item.compress_size, item.file_size), error)
        yield name, item.file_size, lambda: archive.read(item)
    require(pos == end, "ZIP 目录位置错误，请重新打包")


def validate(source: Path, *, models=None):
    if source.is_dir():
        return inspect(files(source), models)
    length = source.stat().st_size
    require(22 <= length <= MAX_BYTES, "请输入完整且不超过 128 MiB 的资源包")
    with source.open("rb") as raw:
        raw.seek(-22, 2)
        tag, disks, n, count, size, offset, comment = struct.unpack("<4sIHHIIH", raw.read(22))
        require(tag == b"PK\x05\x06" and disks == comment == 0 and n == count and
                1 <= n <= MAX_ENTRIES and 0 < size <= n * 1024 and offset + size + 22 == length,
                "ZIP 目录异常，请重新打包（单卷、无注释、最多 1024 项）")
        with zipfile.ZipFile(raw) as archive:
            return inspect(entries(archive, raw, count, offset), models)


def check_layouts(source: Path, against: Path | None):
    """另一包只作下层模型参照。冲突是层间关系，不判为文件损坏。"""
    models, lower = {}, {}
    pack = validate(source, models=models)
    base = validate(against, models=lower) if against else None
    warnings = []
    for path, layout in pack.get("textureLayouts", {}).items():
        model = path.rsplit("/", 2)[0] + "/model.tray"
        owner, slots = (pack, models[model]) if model in models else (base, lower.get(model))
        if slots is None:
            continue
        name = Path(path).stem
        slot = next((s for s in slots if s.name == name and s.mapped), None)
        label = f"{pack['id']} {path} → {owner['id']} {model} 的 {name} 槽"
        if slot is None:
            warnings.append(f"{label}：未匹配到可用的 UV 槽，保留模型原样")
        elif slot.layout and slot.layout != layout:
            warnings.append(f"{label}：布局不匹配，贴图为 {layout}，模型需要 {slot.layout}，跳过此图")
    return pack, warnings


def build(root: Path, output: Path, *, food_order=None):
    require(root.is_dir(), "请指定资源包源目录")
    require(output.suffix == ".sypack" and not output.resolve().is_relative_to(root.resolve()),
            "请把 .sypack 输出到源目录之外")
    validate(root)
    content = list(files(root))
    if food_order is not None:
        paths = ["assets/" + key.replace(":", "/") + "/food.json" for key in food_order]
        actual = {name for name, _, _ in content if name.endswith("/food.json")}
        require(all(re.fullmatch(rf"{SEG}:food/{SEG}", key) for key in food_order)
                and len(paths) == len(actual) and set(paths) == actual,
                "--food-order 须逐行列出全部餐品 ID，每道菜只写一次")
        position = {name: n for n, name in enumerate(["manifest.json"] + paths)}
        content.sort(key=lambda entry: position.get(entry[0], len(position)))
    with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with zipfile.ZipFile(temp, "w") as archive:
            for name, _, read in content:
                # ZIP 的最早可表示日期，避免打包时间和宿主操作系统改变交付物。
                entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, read(), compress_type=zipfile.ZIP_DEFLATED)
        manifest = validate(temp)
        temp.replace(output)
        return manifest
    finally:
        temp.unlink(missing_ok=True)
