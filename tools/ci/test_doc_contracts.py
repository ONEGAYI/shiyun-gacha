"""核对原件还原表，以及可由随附包快照还原的餐品清单。"""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tools.archive.originals import ORIGINALS
from tools.pack.pack_list import locked_pack_keys


ROOT = Path(__file__).resolve().parents[2]
OFFICIAL_LOCK = "art/official.lock.json"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


def ignored_paths(originals, gitignore):
    """只让 Git 读取待验的根规则，不接触原件、上级仓库、个人配置或模板钩子。"""
    build = ROOT / "build/docs-audit"
    build.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as repo:
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TMP", "TEMP", "TMPDIR") if k in os.environ}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, HOME=repo, XDG_CONFIG_HOME=repo)
        git = ["git", "--git-dir=.git", "--work-tree=."]
        subprocess.run([*git, "init", "-q", "-b", "main", "--template="], cwd=repo, env=env, check=True)
        (Path(repo) / ".gitignore").write_bytes(gitignore.encode("utf-8"))
        paths = "".join(p + "\0" for p in originals).encode("utf-8")
        result = subprocess.run([*git, "check-ignore", "--no-index", "--stdin", "-z"],
                                cwd=repo, env=env, input=paths, stdout=subprocess.PIPE)
        # 退出码 0 只保证至少一项生效，1 表示全部未命中。按 NUL 分隔的实际名单逐项核对。
        if result.returncode not in (0, 1):
            result.check_returncode()
        return result.stdout.decode("utf-8").split("\0")[:-1]


def markdown_rows(text):
    """只读顶层单行管道表，单元格为纯文本或单反引号；空行隔开不同表。"""
    fence = ""
    comment = False
    for raw in text.splitlines():
        line = raw.strip()
        if fence:
            if line.startswith(fence) and not line.strip(fence[0]):
                fence = ""
        elif comment or line.startswith("<!--"):
            comment = "-->" not in line
        elif raw.startswith(("    ", "\t")):
            pass  # 缩进代码
        elif marker := re.match(r"`{3,}|~{3,}", line):
            fence = marker[0]
        elif "|" in line:
            cells = re.split(r"(?<!\\)\|", line.removeprefix("|").removesuffix("|"))
            yield [c.strip().replace(r"\|", "|") for c in cells]
            continue
        yield []


class DocContractsTest(unittest.TestCase):
    def table(self, path, document, columns):
        rows = list(markdown_rows(document))
        tables = []
        for i, header in enumerate(rows[:-1]):
            if not set(columns).issubset(header):
                continue
            divider = rows[i + 1]
            if len(divider) != len(header) or not all(re.fullmatch(r":?-+:?", c) for c in divider):
                continue
            self.assertTrue(all(header.count(c) == 1 for c in columns), f"{path}:{i + 1} 表头重复：{header}")
            indices = [header.index(c) for c in columns]
            entries = []
            for number, row in enumerate(rows[i + 2:], i + 3):
                if not row:
                    break
                self.assertGreater(len(row), max(indices), f"{path}:{number} 缺列：{columns}")
                entries.append(tuple(re.sub(r"^`([^`]+)`$", r"\1", row[j]) for j in indices))
            tables.append(entries)
        self.assertEqual(1, len(tables), f"{path} 应有且仅有一张含 {columns} 的表")
        return tables[0]

    def check_archive(self, originals, document, gitignore):
        self.assertEqual(7, len(originals), "tools/archive/originals.py 的 ORIGINALS 应有七条路径")
        self.assertEqual(7, len(set(originals)), "tools/archive/originals.py 的 ORIGINALS 路径重复")
        rows = self.table("docs/archive-originals.md", document, ("还原路径",))
        self.assertCountEqual(originals, [row[0] for row in rows], "docs/archive-originals.md 与 ORIGINALS 不符")

        # 整段核对可发现多余项；段外也不能重复声明或反向排除原件。按原字符串保留大小写和斜杠。
        archive = False
        rules = []
        for line in gitignore.splitlines():
            if line.startswith("#"):
                archive = "docs/archive-originals.md" in line
            elif line and (archive or line.removeprefix("!").removeprefix("/") in originals):
                rules.append(line)
        self.assertCountEqual(["/" + p for p in originals], rules, ".gitignore 归档项与 ORIGINALS 不符")
        self.assertCountEqual(originals, ignored_paths(originals, gitignore), ".gitignore 中有原件未被忽略")

    def check_catalog(self, foods, owners, document):
        self.assertTrue(foods, f"{OFFICIAL_LOCK} 没有餐品")
        for key in ("model", "id"):
            self.assertEqual(len(foods), len({f[key] for f in foods}), f"{OFFICIAL_LOCK} 的 {key} 重复")
        columns = ("原件键", "餐品 ID", "菜名", "推荐分类", "所属包")
        rows = self.table("docs/base-pack.md", document, columns)
        expected = [(f["model"], "shiyun:food/" + f["id"], f["name"], "、".join(f["categories"]),
                     owners[f.get("pack", "base")]) for f in foods]
        self.assertCountEqual(expected, rows, f"docs/base-pack.md 的 {columns} 与 {OFFICIAL_LOCK} 不符")

    def test_archive_paths_match_restore_tool_and_gitignore(self):
        self.check_archive(ORIGINALS, read("docs/archive-originals.md"), read(".gitignore"))

    def test_later_wildcard_can_reinclude_only_some_originals(self):
        document = read("docs/archive-originals.md")
        rules = read(".gitignore") + "\n"
        self.check_archive(ORIGINALS, document, rules + "*.tmp\n!/art/audio/*.tmp\n")

        with self.assertRaisesRegex(AssertionError, "未被忽略") as failure:
            self.check_archive(ORIGINALS, document, rules + "*.wav\n!/art/audio/*.wav\n")
        for path in ORIGINALS:
            self.assertEqual(path.startswith("art/audio/") and path.endswith(".wav"),
                             path in str(failure.exception), path)

    def test_production_tables_match_declared_pack_order_and_membership(self):
        lock = json.loads(read(OFFICIAL_LOCK))
        keys = locked_pack_keys(lock)
        foods = lock["catalog"]["foods"]
        document = read("docs/base-pack.md")
        manifests = {key: lock["packs"][key]["manifest"] for key in keys}
        counts = {key: 0 for key in keys}
        for food in foods:
            self.assertIn(food.get("pack"), counts, f"{food['id']} 没有明确的整包归属")
            counts[food["pack"]] += 1
        self.assertTrue(all(counts.values()), f"{OFFICIAL_LOCK} 中存在空包")
        rows = self.table("docs/base-pack.md", document, ("制作整包", "包 ID", "包版本", "餐品数"))
        self.assertEqual([(m["name"], m["id"], m["version"], str(counts[k])) for k, m in manifests.items()],
                         rows, f"docs/base-pack.md 的整包顺序或内容与 {OFFICIAL_LOCK} 不符")
        self.check_catalog(foods, {k: m["name"] for k, m in manifests.items()}, document)

    def test_archive_needs_seven_distinct_exact_paths_in_each_list(self):
        paths = [f"art/试镜/{i}.png" for i in range(7)]

        def document(names):
            return ("| 文件 | 备注 |\n| --- | --- |\n| `art/其他.png` | 示例 |\n\n"
                    "| 还原路径 | 何时需要 |\n| --- | --- |\n"
                    + "".join(f"| `{name}` | 旧版 |\n" for name in reversed(names)))

        def ignored(names):
            return ("*.log\r\n\r\n# 归档，见 docs/archive-originals.md\r\n"
                    + "".join(f"/{name}\r\n" for name in names)
                    + "\r\n# 生成物\r\n/tools/tmp/\r\n")

        self.check_archive(paths, document(paths), ignored(paths))
        for names in (paths[1:], paths + paths[:1], paths + ["art/旧.png"],
                      ["art/试镜/0.PNG", *paths[1:]], [r"art\试镜\0.png", *paths[1:]]):
            with self.subTest(document=names), self.assertRaisesRegex(AssertionError, "archive-originals.md"):
                self.check_archive(paths, document(names), ignored(paths))
            with self.subTest(gitignore=names), self.assertRaisesRegex(AssertionError, ".gitignore"):
                self.check_archive(paths, document(paths), ignored(names))
        for names in (paths[1:], [paths[1], *paths[1:]]):
            with self.subTest(originals=names), self.assertRaisesRegex(AssertionError, "ORIGINALS"):
                self.check_archive(names, document(names), ignored(names))
        rules = ignored(paths)
        for wrong in (rules.replace("/art/", "art/"), rules.replace("/art/", "# /art/", 1),
                      rules.replace("0.png", "*.png"), rules + f"!/{paths[0]}\n"):
            with self.subTest(rules=wrong), self.assertRaisesRegex(AssertionError, ".gitignore"):
                self.check_archive(paths, document(paths), wrong)

    def test_migration_checks_whole_rows_not_order_or_measured_faces(self):
        owners = {"base": "饼店", "drinks": "茶铺"}
        foods = [
            dict(model="griddle", id="cake", name="薄饼", categories=["主食", "点心"]),
            dict(model="tea", id="tea", name="清茶", categories=["饮品"], pack="drinks"),
        ]
        header = "| 原件键 | 餐品 ID | 菜名 | 推荐分类 | 所属包 | 三角面 |\n| --- | --- | --- | --- | --- | ---: |\n"
        tea = "| `tea` | `shiyun:food/tea` | 清茶 | 饮品 | 茶铺 | 12,345 |\n"
        cake = "| `griddle` | `shiyun:food/cake` | 薄饼 | 主食、点心 | 饼店 | 待测 |\n"
        table = header + tea + cake
        other = "| 原件键 | 备注 |\n| --- | --- |\n| `sample` | 示例 |\n"
        example = f"~~~~md\n~~~\n{table}~~~~\n\n<!--\n{table}-->\n"
        self.check_catalog(foods, owners, example + "\n" + table + "\n" + other)
        self.check_catalog(foods, owners, "菜名 | 推荐分类 | 原件键 | 餐品 ID | 所属包\r\n---|---|---|---|---\r\n"
                           "薄饼 | 主食、点心 | griddle | shiyun:food/cake | 饼店\r\n清茶 | 饮品 | tea | shiyun:food/tea | 茶铺")
        for wrong in (example, other, table + "\n" + table, header + tea, table + tea,
                      table.replace("---", "`---`", 1),
                      table.replace("griddle", "tea"), table.replace("food/cake", "food/griddle"),
                      table.replace("shiyun:food/", ""), table.replace("薄饼", "清茶"),
                      table.replace("主食、点心", "主食"), table.replace("推荐分类", "菜名"),
                      table.replace("茶铺", "饼店"), table.replace("所属包", "包名")):
            with self.subTest(table=wrong), self.assertRaisesRegex(AssertionError, "base-pack.md"):
                self.check_catalog(foods, owners, wrong)
        with self.assertRaisesRegex(AssertionError, r"official\.lock\.json"):
            self.check_catalog([], owners, header)
        for key, duplicate_row in (("model", tea.replace("`tea`", "`griddle`")),
                                   ("id", tea.replace("food/tea", "food/cake"))):
            duplicates = [foods[0], {**foods[1], key: foods[0][key]}]
            with self.subTest(key=key), self.assertRaisesRegex(AssertionError, r"official\.lock\.json"):
                self.check_catalog(duplicates, owners, header + cake + duplicate_row)
