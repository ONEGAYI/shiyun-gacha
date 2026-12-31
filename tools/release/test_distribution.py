"""发版与本机试演共用资产；发布入口须校验身份、版本与实际附件。"""
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import creator_kit
import distribution as dist


# 包版本刻意彼此不同，也不跟随应用版本。
PACKS = {
    "base": ("食运家常", "1.3.0"),
    "drinks-soups": ("饮品与汤", "1.0.0"),
    "western": ("西餐", "1.0.1"),
}
ATTACHMENTS = {slug: f"shiyun-{slug}-{version}.sypack" for slug, (_, version) in PACKS.items()}
STAGED = ["family-unsigned.apk", *ATTACHMENTS.values(), "shiyun-pack-kit-v1.2.3.zip", "notes.md"]


def pack(name="@shiyun/base", version="1.2.0", **fields):
    f = io.BytesIO()
    with ZipFile(f, "w") as z:
        z.writestr("manifest.json", json.dumps({"format": 1, "id": name, "version": version, **fields}))
    return f.getvalue()


class DistributionTests(unittest.TestCase):
    def test_malformed_versions_are_not_channels(self):
        for version, code in [('1.2.3', '0'), ('1.2.3', '1.2'), ('1.2.3', '2100000001'),
                              ('1.2','4'), ('1.02.3','4'), ('1.2.3-rc1','4')]:
            with self.subTest(version=version,code=code), self.assertRaises(ValueError):
                dist.read_version(f"versionCode={code}\nversionName={version}\n")

    def test_release_belongs_to_main_and_version_code_increases(self):
        with TemporaryDirectory() as path:
            def git(*args):
                subprocess.run(["git", "-c", "user.name=Local test", "-c", "user.email=test@example.invalid",
                                "-c", "commit.gpgSign=false", "-c", "tag.gpgSign=false", *args],
                               cwd=path, capture_output=True, check=True)
            git('init','-b','main')
            (Path(path)/'app').mkdir()
            v=Path(path)/'app/version.properties'
            v.write_text('versionName=1.0.0\nversionCode=10\n')
            git('add','app/version.properties')
            git('commit','-m','fixture')
            git('tag','v1.0.0')
            git('update-ref','refs/remotes/origin/main','HEAD')
            v.write_text('versionName=1.1.0\nversionCode=11\n')
            git('commit','-am','fixture two')
            git('tag','v1.1.0')
            # 同名本地分支不能冒充远跟踪主线。
            git('branch','origin/main')
            with self.assertRaises(ValueError):
                dist.check_tag(Path(path), 'v1.1.0', '1.1.0', 11)
            git('update-ref','refs/remotes/origin/main','HEAD')
            for tag, version, code in [('v1.1.0','1.1.0',10),('v1.0.0','1.0.0',11),
                                       ('v1.1.0','1.2.0',11),('v1.1.0-foo','1.1.0',11)]:
                with self.subTest(tag=tag), self.assertRaises(ValueError):
                    dist.check_tag(Path(path), tag, version, code)
            dist.check_tag(Path(path), 'v1.1.0', '1.1.0', 11)
            # 先发布了后继版本，再给 main 历史提交补一个旧标签也不能绕过升级顺序。
            git('checkout','--detach','v1.0.0')
            with self.assertRaisesRegex(ValueError, 'v1.1.0'):
                dist.check_tag(Path(path), 'v1.0.0', '1.0.0', 10)

    def test_apk_must_be_the_official_package_and_version(self):
        valid="package: name='com.suian.shiyungacha' versionCode='15' versionName='1.2.3' platformBuildVersionName='16'"
        dist.check_badging(valid,'1.2.3',15)
        for text in (valid.replace("gacha","gacha.probe"),valid.replace("15","13"),
                     valid.replace("1.2.3","1.2.4"),valid+"\napplication-debuggable\n",""):
            with self.assertRaises(ValueError):
                dist.check_badging(text,'1.2.3',15)

    def test_deliver_exact_embedded_archive_with_its_own_version(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            apk=root/'app-probe-unsigned.apk'
            archive=root/'base.sypack'
            archive.write_bytes(pack())
            def build(blob):
                with ZipFile(apk, 'w') as out:
                    out.writestr("assets/packs/base.sypack",blob)
            build(archive.read_bytes())
            self.assertEqual("1.2.0",dist.check_embedded(apk,archive))
            build(pack(version="1.4.0"))
            with self.assertRaises(ValueError):
                dist.check_embedded(apk,archive)
            for content in [pack(name="@any/other"),pack(version="../../1")]:
                build(content)
                archive.write_bytes(content)
                with self.assertRaises(ValueError):
                    dist.check_embedded(apk,archive)

    def stage_fixture(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        build = root / "app/build"
        cloud = root / "build/distribution"
        apk = build / "outputs/apk/probe/app-probe-unsigned.apk"
        packs = {slug: build / f"packs/{slug}.sypack" for slug in PACKS}
        apk.parent.mkdir(parents=True)
        (build / "packs").mkdir()
        lock = {"format": 1, "packs": {}}
        with ZipFile(apk, "w") as archive:
            for slug, source in packs.items():
                source.write_bytes(pack(f"@shiyun/{slug}", PACKS[slug][1]))
                archive.writestr(f"assets/packs/{source.name}", source.read_bytes())
                lock["packs"][slug] = {
                    "manifest": {"format": 1, "id": f"@shiyun/{slug}", "version": PACKS[slug][1]},
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                }
            # 有残留时逐条列出；stage 是旁路诊断，不额外阻断或重打 APK。
            archive.writestr("assets/fold/frames/001.jpg", b"legacy")
        (root / "art").mkdir()
        (root / "art/official.lock.json").write_text(json.dumps(lock), encoding="utf-8")

        self.validated = []

        def generate(script, *args):
            if script == "tools/pack/cli.py":
                self.validated.append(args)
            elif script == "tools/release/notes.py":
                self.assertEqual(("extract", "--tag", "v1.2.3", "--output"), args[:-1])
                args[-1].write_text("家庭版\n", encoding="utf-8")
            else:
                self.assertEqual("tools/release/creator_kit.py", script)
                creator_kit.publish(args[-1])

        self.enterContext(patch.multiple(dist, ROOT=root, BUILD=build, OUT=cloud))
        # Windows 清空再写回系统环境会丢失空值变量（如 GIT_CONFIG_VALUE_0）。
        env = dict(os.environ, ANDROID_HOME=str(root), GITHUB_REPOSITORY="ci/fork")
        self.enterContext(patch.object(os, "environ", env))
        self.enterContext(patch.object(dist, "run", side_effect=generate))
        align = self.enterContext(patch.object(subprocess, "run"))
        badging = f"package: name='{dist.APP_ID}' versionName='1.2.3' versionCode='15'"
        aapt = self.enterContext(patch.object(subprocess, "check_output", return_value=badging))
        return root, apk, packs, cloud, align, aapt

    def test_local_and_cloud_stage_the_same_six_files_to_separate_directories(self):
        root, apk, packs, cloud, align, aapt = self.stage_fixture()
        local = root / "本地 预演"
        reports = root / "build/reports"
        detail = reports / "apk-size.json"
        summary = reports / "apk-size.md"

        def check_report():
            data = json.loads(detail.read_text(encoding="utf-8"))
            self.assertFalse(data["passed"])
            self.assertEqual("family-unsigned.apk", data["current"]["apk"])
            self.assertEqual(apk.stat().st_size, data["current"]["apk_bytes"])
            self.assertCountEqual([("validate", source) for source in packs.values()], self.validated)
            self.validated.clear()
            for slug, source in packs.items():
                group = slug.replace("-", "_") + "_pack"
                self.assertEqual(source.stat().st_size, data["current"]["groups"][group]["stored_bytes"])
            self.assertIn("assets/fold/frames/", summary.read_text(encoding="utf-8"))

        with redirect_stdout(io.StringIO()):
            dist.stage("1.2.3", 15, "v1.2.3")
            check_report()
            detail.write_text("old")
            summary.write_text("old")
            dist.stage("1.2.3", 15, "v1.2.3", output=local, repo="ONEGAYI/shiyun-gacha")
            check_report()
        sdk = root / "build-tools/36.0.0"
        ext = ".exe" if os.name == "nt" else ""
        align.assert_called_with([sdk / ("zipalign" + ext), "-c", "-P", "16", "4", apk], check=True)
        self.assertEqual([sdk / ("aapt" + ext), "dump", "badging", apk], aapt.call_args.args[0])
        for folder, repo in [(cloud, "ci/fork"), (local, "ONEGAYI/shiyun-gacha")]:
            self.assertCountEqual([p.name for p in folder.iterdir()], STAGED)
            self.assertEqual(apk.read_bytes(), (folder / "family-unsigned.apk").read_bytes())
            text = (folder / "notes.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("家庭版\n"))
            self.assertIn("shiyun-v1.2.3.apk", text)
            for slug, name in ATTACHMENTS.items():
                self.assertEqual(packs[slug].read_bytes(), (folder / name).read_bytes())
                self.assertIn(name, text)
                self.assertIn(PACKS[slug][0], text)
            self.assertIn("从手机导入资源包", text)
            self.assertIn("shiyun-pack-kit-v1.2.3.zip", text)
            self.assertIn(f"套件版本 {creator_kit.SDK_VERSION}", text)
            self.assertNotRegex(text, r"\.probe\b|试演版|本机测试版")
            self.assertIn(f"https://github.com/{repo}/blob/v1.2.3/docs/pack-developer.md", text)

    def test_manual_ci_stages_all_five_assets_without_release_notes(self):
        _, _, _, cloud, _, _ = self.stage_fixture()
        with redirect_stdout(io.StringIO()):
            dist.stage("1.2.3", 15, "")
        self.assertCountEqual([p.name for p in cloud.iterdir()], [n for n in STAGED if n != "notes.md"])

    def test_reject_incomplete_or_changed_creator_archive_before_handing_off_the_apk(self):
        root, _, _, _, _, _ = self.stage_fixture()
        for changed in ("missing", "version"):
            def bad_kit(path):
                with ZipFile(path, "w") as archive:
                    for name, data in creator_kit.contents():
                        if changed == "missing" and name == "tools/breakfast/kitchen.py":
                            continue
                        if changed == "version" and name == "SDK_VERSION":
                            data = b"0.0.0\n"
                        archive.writestr(name, data)
            output = root / changed
            with self.subTest(changed=changed), patch.object(creator_kit, "publish", side_effect=bad_kit):
                with self.assertRaisesRegex(ValueError, "套件"):
                    dist.stage("1.2.3", 15, "", output=output)
                self.assertFalse((output / "family-unsigned.apk").exists())

    def reject_archive(self, apk, entries):
        with ZipFile(apk, "w") as archive:
            for slug, data in entries:
                archive.writestr(f"assets/packs/{slug}.sypack", data)
        with TemporaryDirectory() as folder:
            output = Path(folder) / "candidate"
            with self.assertRaises(ValueError):
                dist.stage("1.2.3", 15, "v1.2.3", output=output)
            self.assertFalse(output.exists())

    def test_stage_rejects_incomplete_or_ambiguous_apk_before_copying(self):
        _, apk, packs, _, _, _ = self.stage_fixture()
        files = {slug: p.read_bytes() for slug, p in packs.items()}
        for slug in files:
            with self.subTest(missing=slug):
                self.reject_archive(apk, [(key, data) for key, data in files.items() if key != slug])
        with self.subTest(extra="extra"):
            self.reject_archive(apk, [*files.items(), ("extra", pack("@shiyun/extra"))])
        with self.subTest(duplicate="western"), self.assertWarns(UserWarning):
            self.reject_archive(apk, [*files.items(), ("western", files["western"])])

    def test_stage_checks_each_identity_version_independence_and_exact_bytes(self):
        _, apk, packs, _, _, _ = self.stage_fixture()
        files = {slug: p.read_bytes() for slug, p in packs.items()}
        for slug, source in packs.items():
            cases = [
                ("错包", pack("@other/pack")),
                ("错版本", pack(f"@shiyun/{slug}", "1.0-rc")),
                ("不能单装", pack(f"@shiyun/{slug}", dependencies={"@other/pack": "1.0.0"})),
            ]
            for reason, changed in cases:
                with self.subTest(slug=slug, reason=reason):
                    source.write_bytes(changed)
                    self.reject_archive(apk, (files | {slug: changed}).items())
            with self.subTest(slug=slug, reason="同版本不同内容"):
                changed = pack(f"@shiyun/{slug}", PACKS[slug][1], description="changed")
                source.write_bytes(changed)
                self.reject_archive(apk, files.items())
            source.write_bytes(files[slug])
            with self.subTest(slug=slug, reason="只有 APK 内的包被替换"):
                self.reject_archive(apk, (files | {slug: changed}).items())

    def test_matching_apk_and_sidecars_must_still_be_the_locked_release(self):
        root, _, packs, cloud, _, _ = self.stage_fixture()
        path = root / "art/official.lock.json"
        original = path.read_text(encoding="utf-8")
        for slug in packs:
            for field in ("sha256", "manifest", "manifest-format"):
                with self.subTest(slug=slug, changed=field):
                    lock = json.loads(original)
                    record = lock["packs"][slug]
                    if field == "sha256":
                        record[field] = "0" * 64
                    elif field == "manifest":
                        record[field]["description"] = "同版本的另一份清单"
                    else:
                        record["manifest"]["format"] = True
                    path.write_text(json.dumps(lock), encoding="utf-8")
                    output = root / f"{slug}-{field}"
                    with self.assertRaisesRegex(ValueError, slug):
                        dist.stage("1.2.3", 15, "v1.2.3", output=output)
                    self.assertFalse(output.exists())
        for field, value in (("format", True), ("packs", {})):
            with self.subTest(invalid=field):
                path.write_text(json.dumps(json.loads(original) | {field: value}), encoding="utf-8")
                output = root / field
                with self.assertRaisesRegex(ValueError, "official.lock.json"):
                    dist.stage("1.2.3", 15, "", output=output)
                self.assertFalse(output.exists())
        path.unlink()
        with self.assertRaisesRegex(FileNotFoundError, "official.lock.json"):
            dist.stage("1.2.3", 15, "")
        self.assertFalse(cloud.exists())

    def test_stage_warns_when_report_directory_unavailable_without_changing_delivery(self):
        root, apk, _, cloud, _, _ = self.stage_fixture()
        (root / "build").mkdir()
        (root / "build/reports").write_text("occupied")
        with redirect_stderr(io.StringIO()) as warning, redirect_stdout(io.StringIO()):
            dist.stage("1.2.3", 15, "v1.2.3")
        self.assertIn("体积报告", warning.getvalue())
        self.assertEqual("occupied", (root / "build/reports").read_text())
        self.assertCountEqual([p.name for p in cloud.iterdir()], STAGED)
        self.assertEqual(apk.read_bytes(), (cloud / "family-unsigned.apk").read_bytes())

    def test_stage_never_puts_reports_in_a_custom_delivery_directory(self):
        root, _, _, _, _, _ = self.stage_fixture()
        output = root / "build/reports"
        with redirect_stderr(io.StringIO()) as warning, redirect_stdout(io.StringIO()):
            dist.stage("1.2.3", 15, "v1.2.3", output=output)
        self.assertCountEqual([p.name for p in output.iterdir()], STAGED)
        self.assertIn("体积报告", warning.getvalue())
