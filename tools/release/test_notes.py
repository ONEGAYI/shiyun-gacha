"""从仓库根目录的实际命令入手；版本、日期和链接均为临时夹具。"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


CLI = Path(__file__).resolve().with_name("notes.py")
TOP = "# Changelog\n\n格式示例：`## X.Y.Z - YYYY-MM-DD`。\n\n## Unreleased - 开发中\n\n"
LATEST = "## 1.10.0 - 2024-02-29\n\n"
BODY = """可以把[菜单][ZIP]发给家人。

### 新增

**分享菜单**（[#11](https://example.org/issues/11)）

- 在手机上导出 [ZIP][]。
- 也可以直接导入[旧格式]。

### 改进

- 在预览页查看来源，`[旧版]` 只是示例。

### 修复

- 保留自己取的菜名。

> **升级提示**：不必重新选菜。
"""
OLD = """## 1.9.9 - 2024-02-29

上一个版本。

### 改进

- 旧版独有的[条目][旧版]。
"""
USED = """[zip]: https://example.org/share "分享菜单"
[旧格式]: https://example.org/v1
"""
LINKS = "<!-- 变更链接 -->\n\n[旧版]: https://example.org/old\n" + USED
LOG = TOP + LATEST + BODY + "\n" + OLD + "\n" + LINKS


class NotesTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "CHANGELOG.md"
        self.output = self.root / "out" / "发布 说明.md"

    def cli(self, source, *args, status=0):
        self.source.write_bytes(source.encode("utf-8"))
        result = subprocess.run([sys.executable, "-B", "-X", "utf8", CLI, *args],
                                cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(status, result.returncode, result.stderr)
        self.assertEqual(source.encode("utf-8"), self.source.read_bytes())
        if status:
            self.assertTrue(result.stderr.strip())
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(self.output.exists())
        return result.stderr

    def extract(self, source, tag="v1.10.0", status=0):
        return self.cli(source, "extract", "--tag", tag, "--output", self.output, status=status)

    def test_check_allows_development_before_and_after_first_release(self):
        draft_only = TOP + "### 新增\n\n- 试试手写菜。\n\n"
        for draft in (draft_only, TOP + BODY + "\n" + LINKS, LOG, draft_only + LOG[len(TOP):]):
            with self.subTest(draft=draft[:80]):
                self.cli(draft, "check")

    def test_extracts_latest_body_and_only_used_definitions(self):
        self.extract("\ufeff" + LOG.replace("\n", "\r\n"))
        self.assertEqual((BODY + "\n" + USED).encode("utf-8"), self.output.read_bytes())

    def test_first_release_without_link_marker(self):
        body = "**选餐**可以中途退出。\n\n### 新增\n\n**接着选**（`a31fa4a`）\n\n- 点[这里][说明]。\n"
        link = "[说明]: https://example.org/resume\n"
        self.extract(TOP + LATEST + body + "\n" + link + "[未引用]: https://example.org/extra")
        self.assertEqual(body + "\n" + link, self.output.read_text(encoding="utf-8"))

    def test_no_release_or_unfinished_changes_block_export(self):
        self.extract(TOP, status=1)
        self.extract(TOP + "### 改进\n\n- 未发布。\n\n" + LOG[len(TOP):], status=1)

    def test_only_exact_latest_tag(self):
        for tag in ("v1.9.9", "v2.0.0", "1.10.0", "v1.10.00", "V1.10.0", "v1.10.0-rc1"):
            with self.subTest(tag=tag):
                self.extract(LOG, tag, status=1)

    def test_bad_headers_dates_order_and_history(self):
        for source in (
            LOG[len(TOP):], LOG.replace(LATEST, "## Unreleased - 开发中\n\n" + LATEST),
            LOG.replace(" - 开发中", ""),
            LOG.replace("1.10.0", "1.010.0"), LOG.replace("1.10.0", "v1.10.0"),
            LOG.replace("2024-02-29", "2023-02-29"), LOG.replace("2024-02-29", "2024-2-29"),
            LOG.replace("1.9.9", "1.10.0"), LOG.replace("1.9.9", "2.0.0"),
            LOG.replace("1.9.9 - 2024-02-29", "1.9.9 - 2024-03-01"),
            LOG.replace("## 1.9.9", " ## 1.9.9"), LOG.replace("## 1.9.9", "##1.9.9"),
            LOG.replace("## 1.9.9", "## 以往版本"), LOG.replace(OLD, "## 1.9.9 - 2024-02-25\n"),
            "```md\n" + LOG + "\n```", LOG.replace("可以把", "<!-- 可以把"),
        ):
            with self.subTest(source=source[:180]):
                self.cli(source, "check", status=1)

    def test_empty_and_malformed_sections(self):
        for body in (
            "", "只有概述。", "### 新增\n\n- 没有概述。", "概述。\n\n### 新增",
            "概述。\n\n### 新增\n\n- - -", "概述。\n\n### 新增\n\n-  ",
            "概述。\n\n### 改进\n\n这不是条目。", "概述。\n\n### 改动\n\n- 新功能。",
            BODY.replace("### 修复", "### 改进"), "概述。\n\n### 新增\n\n### 修复\n\n- 更正。",
            BODY.replace("**分享菜单**", "**分享菜单**\n\n"),
            BODY.replace("（[#11](https://example.org/issues/11)）", ""),
            BODY.replace("- 在手机上导出 [ZIP][]。\n- 也可以直接导入[旧格式]。", ""),
            BODY.replace("可以把", "~~~md\n可以把"), BODY.replace("### 改进", "#### 改进"),
        ):
            with self.subTest(body=body):
                self.cli(TOP + LATEST + body + "\n\n" + LINKS, "check", status=1)

    def test_other_markdown_blocks_are_not_summaries_or_entries(self):
        invalid = ["1. 列表不是概述。\n\n### 新增\n\n- 内容。"]
        for item in ("    缩进代码", "```py", "### 标题", "> 引用", "- 嵌套列表"):
            invalid.append("概述。\n\n### 新增\n\n- " + item)
        for body in invalid:
            with self.subTest(body=body):
                self.extract(TOP + LATEST + body, status=1)

    def test_broken_or_ambiguous_markdown_links_fail_before_writing(self):
        for source in (LOG.replace("[ZIP]", "[未定义]"), LOG + "[ZIP]: https://example.org/again\n",
                       LOG.replace("/11)", "/11"), LOG.replace("[旧版]: https://example.org/old", "[旧版]: ")):
            with self.subTest(source=source[-170:]):
                self.extract(source, status=1)

    def test_cannot_overwrite_the_changelog(self):
        self.cli(LOG, "extract", "--tag", "v1.10.0", "--output", self.source, status=1)


if __name__ == "__main__":
    unittest.main()
