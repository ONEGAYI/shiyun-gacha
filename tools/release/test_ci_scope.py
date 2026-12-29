"""从 GitHub 事件到步骤输出：只在临时 Git 仓库里生成历史。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/ci/scope.py"


class ScopeTests(unittest.TestCase):
    def setUp(self):
        build = ROOT / "build"
        build.mkdir(exist_ok=True)
        work = Path(self.enterContext(tempfile.TemporaryDirectory(dir=build)))
        self.repo = work / "repo"
        self.repo.mkdir()
        self.event = work / "event.json"
        self.output = work / "output"
        self.env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TMP", "TEMP") if k in os.environ}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, data=None):
        return subprocess.check_output(
            ["git", "-c", "user.name=CI", "-c", "user.email=ci@example.invalid", *args],
            input=data, cwd=self.repo, env=self.env, stderr=subprocess.STDOUT).decode().strip()

    def commit(self, *paths, text="# Document\n"):
        for name in paths:
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def expect(self, name, payload, expected):
        self.event.write_bytes(payload if isinstance(payload, bytes) else json.dumps(payload).encode())
        self.output.write_text("existing=ok\n", encoding="utf-8")
        env = dict(self.env, GITHUB_EVENT_NAME=name, GITHUB_EVENT_PATH=str(self.event),
                   GITHUB_OUTPUT=str(self.output))
        result = subprocess.run([sys.executable, "-B", SCRIPT], env=env, cwd=self.repo, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(f"existing=ok\ndocs_only={expected}\n", self.output.read_text(encoding="utf-8"))

    def test_push_uses_the_whole_range_and_appends_one_output(self):
        before = self.commit("seed.txt")
        code = self.commit("app/src/main/App.kt")
        after = self.commit("AGENTS.md", "CONTEXT.md", "docs/adr/有 空格 & $(id).md")
        self.expect("push", {"before": code, "after": after}, "true")
        self.expect("push", {"before": before, "after": after}, "false")

    def test_pr_17_production_notes_ignore_unrelated_main_changes(self):
        docs = ("README.md", "CHANGELOG.md", "tools/gust/PAINT.md", "tools/triptych/README.md")
        fork = self.commit(*docs)
        base = self.commit("app/build.gradle")
        self.git("checkout", "-q", "--detach", fork)
        head = self.commit(*docs, text="# Revised\n")
        self.expect("pull_request", {"pull_request": {"base": {"sha": base}, "head": {"sha": head}}}, "true")
        self.expect("push", {"before": base, "after": head}, "false")

    def test_renames_check_both_paths_and_deletions_count(self):
        code = self.commit("tools/old.py")
        (self.repo / "tools/old.py").unlink()
        docs = self.commit("docs/pack-developer.md")
        self.expect("pull_request", {"pull_request": {"base": {"sha": code}, "head": {"sha": docs}}}, "false")
        (self.repo / "docs/pack-developer.md").unlink()
        deleted = self.commit()
        self.expect("push", {"before": docs, "after": deleted}, "true")
        self.expect("push", {"before": code, "after": deleted}, "false")

    def test_markdown_needs_a_known_location_and_docs_still_excludes_scripts(self):
        before = self.commit("README.md")
        for path in ("app/README.md", "tools/gust/README.md", "tools/pack/MODEL.md", "other.md",
                     ".github/workflows/ci.yml", "docs/check.py", "docs/.md"):
            with self.subTest(path=path):
                after = self.commit(path)
                self.expect("push", {"before": before, "after": after}, "false")
                before = after

    def test_missing_history_and_untrusted_events_keep_daily_checks(self):
        base = self.commit("README.md")
        head = self.commit("docs/pack-developer.md")
        push = {"before": base, "after": head}
        for name in ("workflow_dispatch", "workflow_call", "pull_request", "unknown"):
            with self.subTest(name=name):
                self.expect(name, push, "false")
        for payload in (b"{", {}, {"before": base, "after": None}):
            with self.subTest(payload=payload):
                self.expect("push", payload, "false")
        tree = self.git("rev-parse", base + "^{tree}")
        for before in (head, tree, "HEAD~1", "0" * 40, "a" * 40):
            with self.subTest(before=before):
                self.expect("push", {"before": before, "after": head}, "false")

    def test_local_invocation_without_github_environment_cannot_skip(self):
        result = subprocess.run([sys.executable, "-B", SCRIPT], env=self.env, cwd=self.repo, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(b"docs_only=false", result.stdout.strip())

    def test_special_names_are_one_path_but_executables_and_links_are_not_docs(self):
        before = self.commit("README.md")
        blob = self.git("rev-parse", "HEAD:README.md")
        # 直接构造 Git 树，不要求 Windows 文件系统支持换行文件名和符号链接。
        for mode, name, expected in (("100644", "一行\n二行.md", "true"),
                                     ("100755", "run.md", "false"),
                                     ("120000", "link.md", "false")):
            with self.subTest(name=name):
                docs = self.git("mktree", "-z", data=f"{mode} blob {blob}\t{name}\0".encode())
                tree = self.git("mktree", data=f"040000 tree {docs}\tdocs\n".encode())
                after = self.git("commit-tree", tree, "-p", before, "-m", "test")
                self.expect("push", {"before": before, "after": after}, expected)
