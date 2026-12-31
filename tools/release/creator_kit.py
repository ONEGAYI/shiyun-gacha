"""打包独立的食运资源包制作工具，不依赖 Android 构建或美术环境。"""
import argparse
from io import BytesIO
from pathlib import Path
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/pack"))
from handoff import publish_files

SDK_VERSION = "1.1.0"
FILES = (
    "shiyun-pack.cmd",
    "tools/pack/cli.py",
    "tools/pack/sypack.py",
    "tools/pack/glb.py",
    "tools/pack/tray_model.py",
    "tools/pack/egg_patterns.py",
    "tools/pack/templates.py",
    "tools/pack/template_shapes.py",
    "tools/pack/shape_glb.py",
    "tools/pack/lettering.py",
    "tools/pack/collection.py",
    "tools/pack/food_cost.py",
    "tools/pack/handoff.py",
    "tools/pack/market_publish.py",
    # 只交付通用造型和手机出厂检查，配方、餐品目录及场景导出留给各自的作者。
    "tools/breakfast/kitchen.py",
    "tools/breakfast/tray_core.py",
    "tools/breakfast/mobile_trays.py",
    "tools/breakfast/compact.py",
    "tools/breakfast/tray_quality.py",
    "tools/breakfast/catalog_stills.py",
    "tools/pack/example/LICENSE",
    "tools/pack/example/manifest.json",
    "tools/pack/example/assets/teahouse/food/egg/food.json",
    "tools/pack/cuisine/manifest.json",
    "tools/pack/cuisine/assets/china/facet/cuisine.json",
    "tools/pack/cuisine/assets/china/tag/cantonese.json",
    "tools/pack/cuisine/assets/china/tag/hubei.json",
    "tools/pack/cuisine/assets/china/bindings/places.json",
    "tools/pack/steamer/manifest.json",
    "tools/pack/steamer/assets/river/food/cheung_fun/food.json",
)


def contents():
    guide = (ROOT / "docs/pack-developer.md").read_text(encoding="utf-8")
    yield "README.md", guide.replace("](../tools/", "](tools/").encode()
    yield "SDK_VERSION", (SDK_VERSION + "\n").encode()
    for path in FILES:
        yield path, (ROOT / path).read_bytes()

    # 普通制包、软件渲染和市场发布分别安装所需依赖。
    requirements = "tools/art/requirements.txt"
    lines = (ROOT / requirements).read_text(encoding="utf-8").splitlines()
    pins = {}
    for name in ("numpy", "pillow", "numba", "cryptography"):
        matches = [line for line in lines if line.lower().startswith(name + "==")]
        if len(matches) != 1:
            raise ValueError(f"{requirements} 需要锁定一次 {name} 版本")
        pins[name] = matches[0]
    yield requirements, f"{pins['numpy']}\n{pins['pillow']}\n".encode()
    yield "tools/art/requirements-sdk.txt", f"-r requirements.txt\n{pins['numba']}\n".encode()
    yield "tools/art/requirements-market.txt", f"-r requirements.txt\n{pins['cryptography']}\n".encode()

    # 工具包根指南承接入门和基础包说明，不展示仅在原工程可用的单测和 Android 源码入口。
    for path in ("tools/pack/MODEL.md", "tools/pack/TEXTURES.md", "tools/pack/LABELS.md", "tools/pack/SDK.md",
                 "tools/pack/MARKET.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        text = text.replace("](README.md", "](../../README.md")
        text = text.replace("](../../docs/base-pack.md#", "](../../README.md#")
        text = text.replace("](../../docs/pack-developer.md#", "](../../README.md#")
        lines = [line for line in text.splitlines() if "test_model.py" not in line and "TrayGLMesh.kt" not in line]
        yield path, ("\n".join(lines).rstrip() + "\n").encode()


def publish(output):
    candidate = BytesIO()
    with zipfile.ZipFile(candidate, "w") as archive:
        for name, data in contents():
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    publish_files({output: candidate.getvalue()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="要生成的工具包 ZIP 文件")
    args = parser.parse_args()
    try:
        publish(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(args.output)
