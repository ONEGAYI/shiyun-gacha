"""食运降临 · 离线资源包制作。"""
import argparse
import json
from pathlib import Path
import sys
import zipfile

import sypack


def init(root):
    manifest = {"format": 1, "id": "@home/noodles", "name": "家常面馆",
                "version": "1.0.0", "authors": ["我家"]}
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError(f"{root}：请指定空目录，不覆盖原件")
    for path, data in [("manifest.json", manifest), ("assets/home/food/noodles/food.json", {"name": "葱油拌面"})]:
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(data, out, ensure_ascii=False, indent=2)
            out.write("\n")


def main():
    parser = argparse.ArgumentParser(prog="shiyun-pack", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="在空目录创建两文件示例").add_argument("source", type=Path)
    model = commands.add_parser("import", help="把静态 GLB 编译到资源包源目录")
    model.add_argument("glb", type=Path)
    model.add_argument("source", type=Path)
    model.add_argument("food_id", help="餐品 ID，如 teahouse:food/egg")
    model.add_argument("--mobile", action="append", default=[], help="随惯性轻移的材质槽，可重复")
    model.add_argument("--layout", action="append", default=[], help="槽名=布局，可重复")
    check = commands.add_parser("validate", help="检查源目录或 .sypack")
    check.add_argument("source", type=Path)
    check.add_argument("--against", type=Path, help="用下层模型包检查贴图布局（源目录或 .sypack）")
    build = commands.add_parser("build", help="检查并打包")
    build.add_argument("source", type=Path)
    build.add_argument("-o", "--output", type=Path, required=True)
    build.add_argument("--food-order", type=Path, help="可选：按文件中每行一个餐品 ID 排列目录")
    args = parser.parse_args()
    try:
        if args.command == "init":
            init(args.source)
        if args.command == "import":
            from glb import import_glb
            manifest = import_glb(args.glb, args.source, args.food_id, args.mobile, args.layout)
        elif args.command == "build":
            order = args.food_order.read_text(encoding="utf-8").splitlines() if args.food_order else None
            manifest = sypack.build(args.source, args.output, food_order=order)
        elif args.command == "validate":
            manifest, warnings = sypack.check_layouts(args.source, args.against)
            for warning in warnings:
                print("提示：" + warning, file=sys.stderr)
        else:
            manifest = sypack.validate(args.source)
        print(f"{manifest['id']} {manifest['version']} · {getattr(args, 'output', args.source)}")
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f"{getattr(args, 'glb', args.source)}：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
