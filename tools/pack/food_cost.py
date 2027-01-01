"""成品包压缩、解压体积与手机绘制预算。"""
import re
from zipfile import ZipFile

from sypack import MAX_BYTES, MiB, SEG, require

DEFAULT_KIB = 850
AVERAGE_KIB = 680
DEFAULT_FACES = 50_000
WARN_UNPACKED = 96 * MiB


def check_unpacked(archive: ZipFile, package_name: str) -> str | None:
    """按已验包的全部文件计算解压总量，达到预警线仅返回提示。"""
    total = sum(item.file_size for item in archive.infolist())
    require(total <= MAX_BYTES, f"{package_name}：解压后总大小不能超过 {MAX_BYTES // MiB} MiB")
    if total >= WARN_UNPACKED:
        return (f"容量预警：{package_name} 解压后共 {total} B（{total / MiB:.2f} MiB），"
                f"已达 {WARN_UNPACKED // MiB} MiB 预警线，上限 {MAX_BYTES // MiB} MiB，建议拆包。")


def check_faces(triangles: dict[str, int], *, special_faces: dict[str, int] | None = None) -> None:
    """压缩率不能抵消实际绘制开销。"""
    limits = special_faces or {}
    errors = []
    for key, count in triangles.items():
        limit = limits.get(key, DEFAULT_FACES)
        if count > limit:
            errors.append(f"{key}：{count} 面，最多 {limit} 面")
    if errors:
        raise ValueError("食器三角面超标，请先减少背面和重复配料的细分：" + "；".join(errors))


def measure(archive: ZipFile, rows: list[dict], *, namespace: str | None = None) -> dict[str, int]:
    """按清单 ID 归集各菜目录下的压缩字节，不解压文件。"""
    if not rows:
        raise ValueError("餐品清单为空")
    costs = {}
    for row in rows:
        key = row["id"]
        if key in costs:
            raise ValueError(f"餐品 ID 重复：{key}")
        costs[key] = 0

    if namespace is None:
        # 兼容只传 ZIP 和行的旧调用。跨命名空间的同名菜不能混算。
        scopes = {}
        for item in archive.infolist():
            if match := re.match(rf"assets/({SEG})/food/({SEG})/", item.filename):
                scopes.setdefault(match[1], set()).add(match[2])
        matches = [scope for scope, ids in scopes.items() if ids >= costs.keys()]
        require(len(matches) == 1, f"餐品目录缺失或有歧义，请指定命名空间：{', '.join(costs)}")
        namespace, = matches
    require(isinstance(namespace, str) and re.fullmatch(SEG, namespace), "餐品命名空间无效")
    root = f"assets/{namespace}/food/"
    for item in archive.infolist():
        if not item.filename.startswith(root):
            continue
        key, sep, _ = item.filename[len(root):].partition("/")
        if not sep:
            continue
        if key not in costs:
            raise ValueError(f"清单未列出餐品目录：{root}{key}/")
        if not item.is_dir():
            costs[key] += item.compress_size

    for key, size in costs.items():
        if not size:
            raise ValueError(f"餐品目录缺失或为空：{root}{key}/")
    return costs


def check(costs: dict[str, int], package_bytes: int, *, special_kib: dict[str, int] | None = None) -> None:
    """整包用磁盘上的实际字节数，含共享资源、ZIP 文件头和中央目录。"""
    count = len(costs)
    limits = special_kib or {}
    budgets = [(key, size, limits.get(key, DEFAULT_KIB)) for key, size in costs.items()]
    budgets.append((f"整包（{count} 道 × {AVERAGE_KIB} KiB）", package_bytes, count * AVERAGE_KIB))
    violations = []
    for key, size, limit in budgets:
        excess = size - limit * 1024
        if excess > 0:
            violations.append(f"{key}：{size} B，上限 {limit} KiB，超出 {excess} B")
    if violations:
        details = "\n".join(violations)
        raise ValueError(f"资源包超出体积预算：\n{details}\n"
                         "建议按清单中的压缩字节数从大到小排查，精简模型网格和贴图，并检查重复资源。")
