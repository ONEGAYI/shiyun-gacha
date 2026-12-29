"""食运家常成品包的体积预算，仅用于官方构建。"""
from zipfile import ZipFile


FOOD_ROOT = "assets/shiyun/food/"
DEFAULT_KIB = 850
SPECIAL_KIB = {"egg": 900, "braise": 1600}
AVERAGE_KIB = 680
DEFAULT_FACES = 50_000
SPECIAL_FACES = {"braise": 72_000}


def check_faces(triangles: dict[str, int]) -> None:
    """压缩率不能抵消实际绘制开销。"""
    errors = []
    for key, count in triangles.items():
        limit = SPECIAL_FACES.get(key, DEFAULT_FACES)
        if count > limit:
            errors.append(f"{key}：{count} 面，最多 {limit} 面")
    if errors:
        raise ValueError("食器三角面超标，请先减少背面和重复配料的细分：" + "；".join(errors))


def measure(archive: ZipFile, rows: list[dict]) -> dict[str, int]:
    """按清单 ID 归集各菜目录下的压缩字节，不解压文件。"""
    if not rows:
        raise ValueError("基础包餐品清单为空")
    costs = {}
    for row in rows:
        key = row["id"]
        if key in costs:
            raise ValueError(f"基础包餐品 ID 重复：{key}")
        costs[key] = 0

    for item in archive.infolist():
        if not item.filename.startswith(FOOD_ROOT):
            continue
        key, sep, _ = item.filename[len(FOOD_ROOT):].partition("/")
        if not sep:
            continue
        if key not in costs:
            raise ValueError(f"基础包清单未列出餐品目录：{FOOD_ROOT}{key}/")
        if not item.is_dir():
            costs[key] += item.compress_size

    for key, size in costs.items():
        if not size:
            raise ValueError(f"基础包餐品目录缺失或为空：{FOOD_ROOT}{key}/")
    return costs


def check(costs: dict[str, int], package_bytes: int) -> None:
    """整包用磁盘上的实际字节数，含共享资源、ZIP 文件头和中央目录。"""
    count = len(costs)
    budgets = [(key, size, SPECIAL_KIB.get(key, DEFAULT_KIB)) for key, size in costs.items()]
    budgets.append((f"整包（{count} 道 × {AVERAGE_KIB} KiB）", package_bytes, count * AVERAGE_KIB))
    violations = []
    for key, size, limit in budgets:
        excess = size - limit * 1024
        if excess > 0:
            violations.append(f"{key}：{size} B，上限 {limit} KiB，超出 {excess} B")
    if violations:
        details = "\n".join(violations)
        raise ValueError(f"食运家常超出体积预算：\n{details}\n"
                         "建议按清单中的压缩字节数从大到小排查，精简模型网格和贴图，并检查重复资源。")
