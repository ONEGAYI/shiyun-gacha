"""在仓库根目录检查 CHANGELOG.md，或为指定标签摘出最新正式版正文。"""
import argparse
from datetime import date
from pathlib import Path
import re
import sys


CHANGELOG = Path("CHANGELOG.md")
DRAFT = "Unreleased - 开发中"
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
RELEASE = re.compile(rf"({VERSION}) - ([0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}})")
TOPIC = re.compile(r"\*\*([^*]+)\*\*（(.+)）")
REFERENCE = re.compile(r"#[1-9][0-9]*\b|\b[0-9a-f]{7,40}\b")
# 概述和条目应是正文。允许行内加粗、代码和链接，不把嵌套的块当正文。
BLOCK = re.compile(r"^(?: {4}| {0,3}(?:\t|[><]|`{3}|~{3}|(?:#{1,6}|[*+-]|[0-9]{1,9}[.)])(?:\s|$)))",
                   re.MULTILINE)

# 本项目采用单行 Markdown 链接和定义；代码里的示例不是链接。
TARGET = r'(?:<[^<>\n]+>|(?:[^\s()<>]|\([^()\n]*\))+)(?:[ \t]+"[^"\n]*")?'
DEFINITION = re.compile(rf" {{0,3}}\[([^\[\]\n]+)\]:[ \t]*{TARGET}")
LINK = re.compile(rf"`[^`\n]*`|\[([^\[\]\n]*)\](?:\[([^\[\]\n]*)\]|\(({TARGET})\))?")


def label(key):
    return " ".join(key.split()).casefold()


def split_log(text):
    """先划清版本边界，避免把写坏的标题或代码示例当成上版正文。"""
    sections = []
    definitions = {}
    footer = False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line == "<!-- 变更链接 -->" and not footer:
            footer = True
        elif match := DEFINITION.fullmatch(line):
            key = label(match[1])
            if not key or key in definitions:
                raise ValueError(f"第 {n} 行：链接标识为空或重复：[{match[1]}]")
            definitions[key] = line
        elif footer:
            if line:
                raise ValueError(f"第 {n} 行：变更链接区只接受 [标识]: 地址")
        elif "<!--" in line or re.match(r"\s*(?:`{3}|~{3}|<)", line):
            raise ValueError(f"第 {n} 行：请使用普通段落和列表，不使用代码围栏或 HTML")
        elif line.startswith("## "):
            sections.append((line[3:], []))
        elif line.lstrip().startswith("#") and not (
            (not sections and line.startswith("# ")) or (sections and line.startswith("### "))
        ):
            raise ValueError(f"第 {n} 行：标题格式错误：{line}")
        elif sections:
            sections[-1][1].append(raw if line else "")
    if not sections or sections[0][0] != DRAFT:
        raise ValueError(f"首个二级标题应为 ## {DRAFT}")
    return [(title, "\n".join(lines).strip("\n")) for title, lines in sections], definitions


def is_text(content):
    return re.search(r"[^\W_]", content) and not BLOCK.search(content)


def check_body(title, body):
    overview, *categories = re.split(r"^### ", body, flags=re.MULTILINE)
    if (overview or title != DRAFT) and not is_text(overview):
        raise ValueError(f"{title}：在首个分类前写一段版本概述")
    if not categories:
        raise ValueError(f"{title}：缺少新增、改进或修复分类")

    seen = set()
    for category in categories:
        name, _, rows = category.partition("\n")
        if name not in ("新增", "改进", "修复") or name in seen:
            raise ValueError(f"{title}：未知或重复的分类「{name}」")
        seen.add(name)
        pending = "分类"
        in_item = False
        lines = rows.splitlines()
        for i, line in enumerate(lines):
            if not line:
                in_item = False
                continue
            if line.startswith("**"):
                topic = TOPIC.fullmatch(line)
                if not topic or not topic[1].strip() or not REFERENCE.search(topic[2]):
                    raise ValueError(f"{title}：主题应为 **主题**（工单号或提交号）：{line}")
                if (i and lines[i - 1]) or (i + 1 < len(lines) and lines[i + 1]):
                    raise ValueError(f"{title}：主题前后应留空行：{line}")
                if pending == "主题":
                    raise ValueError(f"{title}：上一主题缺少条目")
                pending = "主题"
            elif line.startswith("- ") and is_text(line[2:]):
                pending = None
                in_item = True
            elif in_item and line.startswith("  ") and not BLOCK.match(line[2:]):
                continue
            elif not pending and line.startswith("> ") and is_text(line[2:]):
                in_item = False
            else:
                raise ValueError(f"{title} / {name}：请用「- 内容」列出变更：{line}")
        if pending:
            raise ValueError(f"{title} / {name}：{pending}缺少条目")


def used_links(title, body, definitions):
    used = set()
    for match in LINK.finditer(body):
        text, ref, target = match.groups()
        if text is None or target is not None:
            continue
        if ref is None and body[match.end():match.end() + 1] in ("(", "["):
            raise ValueError(f"{title}：链接格式错误：[{text}]")
        key = label(ref or text)
        if key not in definitions:
            raise ValueError(f"{title}：缺少链接定义 [{key}]")
        used.add(key)
    return used


def release_notes(text, tag=None):
    """两种模式都检查整份日志；只有发布时才要求开发段已清空、最新版本匹配。"""
    sections, definitions = split_log(text)
    draft = sections[0][1]
    if draft:
        if tag is not None:
            raise ValueError("Unreleased 仍有未结转内容，请先转正并重建空的开发段")
        check_body(DRAFT, draft)
        used_links(DRAFT, draft, definitions)

    latest = None
    previous = None
    for title, body in sections[1:]:
        match = RELEASE.fullmatch(title)
        if not match:
            raise ValueError(f"正式版标题应为 ## X.Y.Z - YYYY-MM-DD：{title}")
        version, day = match.groups()
        try:
            date.fromisoformat(day)
        except ValueError as error:
            raise ValueError(f"{title}：无效的发布日期") from error
        number = tuple(map(int, version.split(".")))
        if previous and (number >= previous[0] or day > previous[1]):
            raise ValueError(f"{title}：版本号不得重复，版本和日期应由新到旧")
        previous = number, day
        check_body(title, body)
        used = used_links(title, body, definitions)
        if latest is None:
            latest = version, body, used

    if tag is None:
        return
    if latest is None:
        raise ValueError("尚无正式版本，不能摘录发布说明")
    version, body, used = latest
    if tag != f"v{version}":
        raise ValueError(f"标签 {tag} 与最新版本 v{version} 不一致")
    links = "\n".join(line for key, line in definitions.items() if key in used)
    return body + ("\n\n" + links if links else "") + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("check", help="检查格式，允许尚未发布的变更")
    extract = commands.add_parser("extract", help="检查后导出最新正式版的 Markdown 正文")
    extract.add_argument("--tag", required=True, help="vX.Y.Z")
    extract.add_argument("--output", type=Path, required=True, help="发布说明输出文件")
    args = parser.parse_args()
    try:
        text = CHANGELOG.read_text(encoding="utf-8-sig")
        if args.command == "check":
            release_notes(text)
            print(f"{CHANGELOG} 检查通过")
        else:
            notes = release_notes(text, args.tag)
            if args.output.exists() and args.output.samefile(CHANGELOG):
                raise ValueError("输出文件不能覆盖变更日志")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(notes, encoding="utf-8", newline="\n")
    except (ValueError, OSError) as error:
        print(f"{CHANGELOG}：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
