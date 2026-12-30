"""只用内联夹具和临时 Git 索引，不依赖联网、片库或本机工作树状态。"""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.ci import doc_links


class MarkdownTest(unittest.TestCase):
    def targets(self, text):
        return [href for _, href in doc_links.parse(text).links]

    def test_nested_image_balanced_paths_escapes_and_titles(self):
        self.assertEqual(["img/a(1).jpg", "./guide(zh(v2)).md", "a b).md", "x).md"], self.targets(
            r"""[![图](img/a(1).jpg '缩略图')](./guide(zh(v2)).md "看 [这里](假链接)")
[空格](<a b).md> (标题)) [转义](x\).md)
\[示例](假链接) [转义\](假链接)] ](孤立) [缺右括号](file(zh).md"""))

    def test_fences_require_matching_character_length_and_closing_line(self):
        self.assertEqual([(7, "a.md"), (11, "b.md")], doc_links.parse(
            """  ````python
```
~~~~
```` still code
[例](missing.md)
   `````
[真](a.md)
~~~md
[例](missing.md)
~~~
[真](b.md)""").links)

    def test_comments_and_code_do_not_mask_adjacent_prose(self):
        page = doc_links.parse("""`[例](x)` `` [例](x) ` <!-- `` [真](a)
[真](b) <!-- [例](x) --> [真](c) <!--
~~~
## 看不到
--> [真](d) ` [真](e)
""")
        self.assertEqual([(1, "a"), (2, "b"), (2, "c"), (5, "d"), (5, "e")], page.links)
        self.assertFalse(page.anchors)

    def test_reference_definitions_follow_block_boundaries_not_paragraph_text(self):
        self.assertEqual(["start.md", "next file.md", "a", "b", "c", "d", "e"], self.targets(
            """[start]: start.md
   [folded]:
     <next file.md>
     "标题"
[third]: a (标题)
用 [入口][start] 和 ![folded][]，下面只是正文
[示例]: not-a-link.md
## 新章
[after-atx]: b
小节
===
[after-setext]: c
* * *
[rule]: d
~~~
[example]: not-a-link.md
~~~
[fence]: e '标题'

[^note]: footnote-text

    [indent]: code.md

[bad]: invalid destination with spaces
"""))

    def test_atx_setext_duplicate_slugs_and_explicit_anchors(self):
        page = doc_links.parse("""## 独立审片 · 出笼跟镜 V19.2 ###
# **开始** `CLI_ID`
开始 CLI_ID
----
## [用法](README.md)
<a name="custom"></a>
<a id='section'></a>
`<a id="hidden">`
~~~
## 隐藏
~~~""")
        self.assertEqual({"独立审片--出笼跟镜-v192", "开始-cli_id", "开始-cli_id-1", "用法",
                          "custom", "section"}, page.anchors)

    def test_attribute_suffixes_and_emphasis_are_not_part_of_the_anchor(self):
        page = doc_links.parse("""<a data-id="not-an-anchor"></a>
## _FAQ_ 和 __CLI__ 的 CODE_ID
## `_private_`""")
        self.assertEqual({"faq-和-cli-的-code_id", "_private_"}, page.anchors)

    def test_scope_is_not_the_ci_shortcut_list(self):
        for path in ("README.md", "docs/archive-originals.md", "tools/pack/MODEL.md",
                     "art/audio/table/README.md", "new/中文.MD"):
            self.assertTrue(doc_links.checked_page(path), path)
        for path in ("tests/fixtures/sample.md", "tools/testdata/fake.md",
                     "docs/archive/log.md", "docs/check.py"):
            self.assertFalse(doc_links.checked_page(path), path)


class WorktreeTest(unittest.TestCase):
    def setUp(self):
        work = Path(__file__).resolve().parents[2] / "build/docs-audit"
        work.mkdir(parents=True, exist_ok=True)
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=work)))
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TMP", "TEMP") if k in os.environ}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.enterContext(patch.dict(os.environ, env, clear=True))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.write("README.md", "")
        self.write("docs/中文 指南.md", "# 章节 A")
        self.write("Assets/pic(1).png", "")
        self.write("tests/fixtures/demo.md", "[错](missing)")
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        self.write("draft.md", "[错](bad)")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def check(self, expected):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            self.assertEqual(expected, doc_links.main(self.root), output.getvalue())
        return output.getvalue()

    def test_working_copy_relative_paths_fragments_and_offline_scope(self):
        self.write("README.md", """# 入口
[节](docs/中文%20指南.md?view=1#%E7%AB%A0%E8%8A%82-a) [自己](#入口)
[目录](Assets/) [另一个](docs) [根](/README.md) [图](Assets/pic(1).png#L2)
[视频](http://127.0.0.1:47652/#absent) [网站](https://invalid.invalid/)
[邮件](mailto:example@invalid.invalid) [协议相对](//invalid.invalid/a)
""")
        self.write("docs/中文 指南.md", "# 章节 A\n[上层](../README.md)")
        self.assertIn("2 页，7 个仓内目标，2 处章节", self.check(0))

    def test_broken_file_directory_case_anchor_and_definition_have_source_lines(self):
        self.write("README.md", """[未跟踪](draft.md)
[出界](../README.md)
[文件夹](assets/)
[文件](Assets/Pic(1).png)
[章节](<docs/中文 指南.md#改名了>)
[页内](#不存在)
[伪目录](README.md/)
[删掉的][manual]

[manual]: removed.md
""")
        output = self.check(1)
        for line, target in ((1, "draft.md"), (2, "../README.md"), (3, "assets/"),
                             (4, "Assets/Pic(1).png"), (5, "#改名了"), (6, "#不存在"),
                             (7, "README.md/"), (10, "removed.md")):
            self.assertIn(f"README.md:{line}:", output)
            self.assertIn(target, output)

    def test_deleted_tracked_file_cannot_keep_directory_alive(self):
        self.write("README.md", "[目录](Assets/)\n![图](Assets/pic(1).png)")
        (self.root / "Assets/pic(1).png").unlink()
        output = self.check(1)
        self.assertIn("README.md:1:", output)
        self.assertIn("README.md:2:", output)


if __name__ == "__main__":
    unittest.main()
