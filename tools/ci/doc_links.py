"""离线核对 Git 跟踪的 Markdown 中的仓内路径和章节。

覆盖单行链接、图片和块首引用定义（目标、标题各可另起一行）。按定义检查一次，
不猜测普通方括号是否为未定义引用。章节按仓内 ATX / Setext 标题及 a 标签检查。
不解析多行行内代码、跨行标题引号、嵌套容器块或任意 HTML。
"""
from dataclasses import dataclass, field
import html
from pathlib import Path, PurePosixPath
import posixpath
import re
import string
import subprocess
from urllib.parse import unquote


@dataclass
class Page:
    links: list[tuple[int, str]] = field(default_factory=list)
    anchors: set[str] = field(default_factory=set)


def checked_page(name):
    # 排除刻意损坏的测试夹具和只读历史记录；docs/archive-originals.md 是现行说明。
    return (name.lower().endswith(".md") and not name.startswith("docs/archive/")
            and not {"fixtures", "testdata"}.intersection(name.split("/")[:-1]))


def prose_lines(text):
    """围栏及注释内的内容不改变彼此的状态；每行仍占原来的行号。"""
    fence = None
    comment = False

    def mask(match):
        nonlocal comment
        if match[1]:
            # 保留行内代码对标题锚点有意义的文字，屏蔽其中的链接、标签和注释标记。
            return "`" + re.sub(r"[^\w -]", "", match[2]) + "`"
        if match[0].startswith("<!--"):
            comment = not match[0].endswith("-->")
            return ""
        return match[0]  # 反斜杠转义

    for line in text.splitlines():
        if fence:
            if fence.fullmatch(line):
                fence = None
            yield ""
            continue
        if comment:
            _, end, line = line.partition("-->")
            comment = not end
        elif opening := re.match(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})", line):
            marker = opening[1]
            fence = re.compile(r" {0,3}" + marker + marker[0] + r"*[ \t]*")
            yield ""
            continue
        yield re.sub(r"\\.|(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)|<!--.*?(?:-->|$)", mask, line)


TITLE = r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\)'''
TAIL = re.compile(rf"(?:[ \t]+(?P<title>{TITLE}))?[ \t]*(?P<close>\)|$)")
ANGLE = re.compile(r"<((?:\\.|[^<>\\])*)>")
ESCAPE = re.compile(r"\\([" + re.escape(string.punctuation) + "])")
ANCHOR = re.compile(r"""<a(?=\s)[^>]*?\s(?:id|name)\s*=\s*(["'])([^>]*?)\1[^>]*>""", re.I)


def destination(line, start, *, inline):
    """读一个目标及可选标题，内联必须闭合，引用定义必须到行尾。"""
    while start < len(line) and line[start] in " \t":
        start += 1
    if line.startswith("<", start):
        angle = ANGLE.match(line, start)
        if not angle:
            return None
        href, end = angle[1], angle.end()
    else:
        end, depth = start, 0
        while end < len(line) and line[end] not in " \t":
            if ESCAPE.match(line, end):
                end += 2
                continue
            if line[end] == "(":
                depth += 1
            elif line[end] == ")":
                if not depth:
                    break
                depth -= 1
            end += 1
        if depth or (not inline and end == start):
            return None
        href = line[start:end]
    tail = TAIL.match(line, end)
    if not tail or bool(tail["close"]) != inline:
        return None
    return html.unescape(ESCAPE.sub(r"\1", href)), tail


def inline_links(line):
    """按方括号深度处理 [![图](图址)](页址)，不再解析目标或标题内的标记。"""
    depth = end = 0
    labels, links = [], []
    for token in re.finditer(r"\\.|\[|\]", line):
        if token.start() < end:
            continue
        if token[0] == "[":
            depth += 1
        elif token[0] == "]" and depth:
            depth -= 1
            if line.startswith("(", token.end()):
                result = destination(line, token.end() + 1, inline=True)
                if result:
                    href, tail = result
                    links.append(href)
                    labels.append(line[end:token.end()])
                    end = tail.end()
    return "".join(labels) + line[end:], links


def definition(lines, index):
    match = re.match(r" {0,3}\[(?!\^)((?:\\.|[^\[\]\\])+)\]:[ \t]*", lines[index])
    if not match or not match[1].strip():
        return None
    start = match.end()
    if start == len(lines[index]):
        index, start = index + 1, 0
    if index >= len(lines):
        return None
    result = destination(lines[index], start, inline=False)
    if not result:
        return None
    href, tail = result
    index += 1
    if not tail["title"] and index < len(lines) and re.fullmatch(TITLE, lines[index].strip()):
        index += 1
    return href, index


def add_heading(anchors, title):
    title = html.unescape(re.sub(r"<[^>]*>", "", title)).strip().lower()
    # 去掉成对的强调符，保留标识符中的下划线。
    title = re.sub(r"(?<![\w`])(_{1,2})(?=\S)(.+?)(?<=\S)\1(?![\w`])", r"\2", title)
    base = slug = re.sub(r"[^\w -]", "", title).replace(" ", "-")
    number = 0
    while slug in anchors:
        number += 1
        slug = f"{base}-{number}"
    anchors.add(slug)


def parse(text):
    page = Page()
    lines = list(prose_lines(text))
    paragraph = []
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if not line.strip():
            paragraph.clear()
            continue
        if not paragraph:
            if line.startswith(("    ", "\t")):
                continue
            # 引用定义不能打断正文段落。连续定义、标题或分隔线之后则可以。
            if ref := definition(lines, index - 1):
                page.links.append((index, ref[0]))
                index = ref[1]
                continue
        if paragraph and re.fullmatch(r" {0,3}(?:=+|-+)[ \t]*", line):
            add_heading(page.anchors, " ".join(paragraph))
            paragraph.clear()
            continue
        if re.fullmatch(r" {0,3}([*_-])(?:[ \t]*\1){2,}[ \t]*", line):
            paragraph.clear()
            continue

        label, links = inline_links(line)
        page.links.extend((index, href) for href in links)
        for tag in ANCHOR.finditer(label):
            page.anchors.add(html.unescape(tag[2]))
        if atx := re.match(r" {0,3}#{1,6}(?:[ \t]+|$)(.*)", label):
            add_heading(page.anchors, re.sub(r"[ \t]+#+[ \t]*$", "", atx[1]))
            paragraph.clear()
        else:
            paragraph.append(label.strip())
    return page


def resolve(source, href):
    location, _, fragment = href.partition("#")
    path = unquote(location.partition("?")[0])
    if path.startswith("/"):
        target = posixpath.normpath(path[1:])
    elif path:
        target = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
    else:
        target = source
    return target, path.endswith("/"), unquote(fragment)


def main(root=Path(__file__).resolve().parents[2]):
    # 索引用于确定范围和精确大小写，工作树用于读取未提交的修订、剔除已删除文件。
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=root)
    files = {name for name in raw.decode().split("\0") if name and
             (root / name).is_file(follow_symlinks=False)}
    directories = {p.as_posix() for name in files for p in PurePosixPath(name).parents}
    pages = {name: parse((root / name).read_text(encoding="utf-8-sig"))
             for name in sorted(files) if checked_page(name)}
    if not pages:
        print("未找到 Git 跟踪的 Markdown 文档")
        return 1

    targets = sections = errors = 0
    for source, page in pages.items():
        for number, href in page.links:
            if re.match(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)", href):
                continue
            targets += 1
            target, directory, fragment = resolve(source, href)
            if target in directories:
                continue
            if directory or target not in files:
                reason = "路径不存在、未跟踪或大小写不符"
            elif fragment and target in pages:
                sections += 1
                if fragment in pages[target].anchors:
                    continue
                reason = "未找到章节"
            else:
                continue
            print(f"{source}:{number}: {reason}：{href}")
            errors += 1
    print(f"Markdown：{len(pages)} 页，{targets} 个仓内目标，{sections} 处章节，{errors} 处错误")
    return int(errors != 0)


if __name__ == "__main__":
    raise SystemExit(main())
