"""只有明确的纯文档差异才能跳过日常 Android 构建。"""
import json
import os
from pathlib import Path
import re
import subprocess


# tools/ 也含制作工具和开发者套件的输入，只放行核过的两份制片说明。
DOCUMENTS = {
    b"README.md", b"CHANGELOG.md", b"AGENTS.md", b"CONTEXT.md",
    b"tools/gust/PAINT.md", b"tools/triptych/README.md",
}


def docs_only():
    name = os.environ.get("GITHUB_EVENT_NAME")
    if name not in ("push", "pull_request"):
        return False
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    # PR 只看从分叉点引入的改动；push 直接比较推送前后的快照。
    if name == "pull_request":
        pr = event["pull_request"]
        base, head = pr["base"]["sha"], pr["head"]["sha"]
        options = ["--merge-base"]
    else:
        base, head = event["before"], event["after"]
        options = []
    if not all(re.fullmatch("[0-9a-f]{40}", sha) and sha != "0" * 40 for sha in (base, head)):
        return False

    # 拆开重命名，旧路径和新路径都必须是文档。-z 保留文件名中的换行和其他特殊字符。
    raw = subprocess.check_output([
        "git", "diff", "--raw", "-z", "--no-renames", "--ignore-submodules=none", *options,
        base + "^{commit}", head + "^{commit}", "--",
    ])
    if not raw.endswith(b"\0"):
        return False
    # 范围判断先于 setup-python，不能依赖 Python 3.13 的 batched(strict=True)。
    fields = iter(raw[:-1].split(b"\0"))
    for header, path in zip(fields, fields, strict=True):
        # 只允许普通非可执行文件的增加、修改和删除。
        if not header.startswith((b":000000 100644 ", b":100644 100644 ", b":100644 000000 ")):
            return False
        if path not in DOCUMENTS and not re.fullmatch(rb"docs/(?:[^/]+/)*[^/]+\.md", path):
            return False
    return True


def main():
    destination = os.environ.get("GITHUB_OUTPUT")
    if not destination:
        print("docs_only=false")
        return
    try:
        skip = docs_only()
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError):
        skip = False
    with open(destination, "a", encoding="utf-8") as output:
        print(f"docs_only={str(skip).lower()}", file=output)


if __name__ == "__main__":
    main()
