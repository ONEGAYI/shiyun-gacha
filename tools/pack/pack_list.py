"""只用标准库读取声明的包顺序，供制作、交接和发行共用。"""
import ntpath
import re


def pack_keys(catalog: dict) -> tuple[str, ...]:
    """依照目录的声明顺序返回包的短 ID。"""
    keys = catalog.get("packs") if isinstance(catalog, dict) else None
    if not isinstance(keys, list) or not keys:
        raise ValueError("catalog.packs 须为非空数组")
    seen = set()
    for key in keys:
        # 与 sypack.SEG 一致；包名还会直接用作 Windows 文件名。
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9_-]{1,60}", key) or ntpath.isreserved(key):
            raise ValueError(f"catalog.packs 包名无效：{key!r}")
        if key in seen:
            raise ValueError(f"catalog.packs 包名重复：{key}")
        seen.add(key)
    return tuple(keys)


def locked_pack_keys(lock: dict) -> tuple[str, ...]:
    """验证交接锁与目录的包名一一对应；对象的键顺序不决定包顺序。"""
    if not isinstance(lock, dict) or type(lock.get("format")) is not int or lock["format"] != 1:
        raise ValueError("official.lock.json 格式版本不符")
    keys = pack_keys(lock.get("catalog"))
    packs = lock.get("packs")
    if not isinstance(packs, dict) or packs.keys() != set(keys):
        raise ValueError("锁内 packs 与 catalog.packs 清单不符")
    return keys
