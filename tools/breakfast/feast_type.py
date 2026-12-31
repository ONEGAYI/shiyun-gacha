"""制作桌面与食记的公共字模，或按指定键与文字制作单张题字。"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pack"))
from lettering import render_labels


BUTTONS = dict(home="早市晴光", wall="今日食签", menu="早市食单", open="今天吃什么",
               accept="就吃这个", again="整餐重抽", mix="今日搭配", book="食记",
               mark="食运降临", finish="用餐愉快")


def render(base, single=None, *, buttons_only=False):
    if single is not None:
        labels = dict([single])
    elif buttons_only:
        labels = BUTTONS
    else:
        # 旧审片命令还可一次输出按钮和早餐题字，桌面单独构建不需餐品原件。
        lock = Path(__file__).resolve().parents[2] / "art/official.lock.json"
        rows = json.loads(lock.read_text(encoding="utf-8"))["catalog"]["foods"]
        labels = {row["model"]: row["name"] for row in rows if row["model"] != "braise"}
        labels.update(BUTTONS)
    render_labels(base, labels)
    print("signs", len(labels))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--buttons-only", action="store_true", help="只画公共字模")
    parser.add_argument("single", nargs="*", help="单张题字的键和文字")
    args = parser.parse_args()
    if args.single and (args.buttons_only or len(args.single) != 2):
        parser.error("请指定 --buttons-only，或提供单张题字的键和文字")
    render(args.out, args.single or None, buttons_only=args.buttons_only)
