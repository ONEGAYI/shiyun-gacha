"""打包独立的食运资源包制作工具，不依赖 Android 构建或美术环境。"""
import argparse
from pathlib import Path
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[2]
FILES = (
    "shiyun-pack.cmd",
    "tools/pack/cli.py",
    "tools/pack/sypack.py",
    "tools/pack/glb.py",
    "tools/pack/tray_model.py",
    "tools/pack/egg_patterns.py",
    "tools/pack/templates.py",
    # templates → export → check；templates → tray_mesh → recipes → kitchen。
    "tools/art/players/export.py",
    "tools/art/players/check.py",
    "tools/breakfast/kitchen.py",
    "tools/breakfast/tray_mesh.py",
    "tools/breakfast/recipes.py",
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
    for path in FILES:
        yield path, (ROOT / path).read_bytes()

    # 复用原工程的版本锁定，不要求作者安装场景烘焙用的库。
    requirements = "tools/art/requirements.txt"
    lines = (ROOT / requirements).read_text(encoding="utf-8").splitlines()
    pins = [line for line in lines if line.lower().startswith(("numpy==", "pillow=="))]
    if sorted(line.split("==")[0].lower() for line in pins) != ["numpy", "pillow"]:
        raise ValueError(f"{requirements} 需要各锁定一次 NumPy 和 Pillow 版本")
    yield requirements, ("\n".join(pins) + "\n").encode()

    # 工具包根指南承接入门和基础包说明，不展示仅在原工程可用的单测和 Android 源码入口。
    for path in ("tools/pack/MODEL.md", "tools/pack/TEXTURES.md", "tools/pack/LABELS.md"):
        text = (ROOT / path).read_text(encoding="utf-8")
        text = text.replace("](README.md", "](../../README.md")
        text = text.replace("](../../docs/base-pack.md#", "](../../README.md#")
        lines = [line for line in text.splitlines() if "test_model.py" not in line and "TrayGLMesh.kt" not in line]
        yield path, ("\n".join(lines).rstrip() + "\n").encode()


def publish(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as stage:
        candidate = Path(stage) / "kit.zip"
        with zipfile.ZipFile(candidate, "w") as archive:
            for name, data in contents():
                entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
        candidate.replace(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="要生成的工具包 ZIP 文件")
    args = parser.parse_args()
    try:
        publish(args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(args.output)
