"""发版与本机试演共用资产；发布入口须校验身份、版本与实际附件。"""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import distribution as dist


def pack(name="@shiyun/base", version="1.2.0"):
    f = io.BytesIO()
    with ZipFile(f,"w") as z:
        z.writestr("manifest.json",json.dumps({"id":name,"version":version}))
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

    def test_local_and_cloud_stage_the_same_four_files_to_separate_directories(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        build = root / "app/build"
        cloud = root / "build/distribution"
        local = root / "本地 预演"
        apk = build / "outputs/apk/probe/app-probe-unsigned.apk"
        base = build / "packs/base.sypack"
        apk.parent.mkdir(parents=True)
        base.parent.mkdir(parents=True)
        base.write_bytes(pack())
        with ZipFile(apk, "w") as archive:
            archive.writestr("assets/packs/base.sypack", base.read_bytes())

        def generate(script, *args):
            if script == "tools/pack/cli.py":
                self.assertEqual(("validate", base), args)
            elif script == "tools/release/notes.py":
                self.assertEqual(("extract", "--tag", "v1.2.3", "--output"), args[:-1])
                args[-1].write_text("家庭版\n", encoding="utf-8")
            else:
                self.assertEqual("tools/release/creator_kit.py", script)
                args[-1].write_bytes(b"kit")

        self.enterContext(patch.multiple(dist, BUILD=build, OUT=cloud))
        # Windows 清空再写回系统环境会丢失空值变量（如 GIT_CONFIG_VALUE_0）。
        env = dict(os.environ, ANDROID_HOME=str(root), GITHUB_REPOSITORY="ci/fork")
        self.enterContext(patch.object(os, "environ", env))
        self.enterContext(patch.object(dist, "run", side_effect=generate))
        align = self.enterContext(patch.object(subprocess, "run"))
        badging = f"package: name='{dist.APP_ID}' versionName='1.2.3' versionCode='15'"
        aapt = self.enterContext(patch.object(subprocess, "check_output", return_value=badging))
        with redirect_stdout(io.StringIO()):
            dist.stage("1.2.3", 15, "v1.2.3")
            dist.stage("1.2.3", 15, "v1.2.3", output=local, repo="ONEGAYI/shiyun-gacha")
        sdk = root / "build-tools/36.0.0"
        ext = ".exe" if os.name == "nt" else ""
        align.assert_called_with([sdk / ("zipalign" + ext), "-c", "-P", "16", "4", apk], check=True)
        self.assertEqual([sdk / ("aapt" + ext), "dump", "badging", apk], aapt.call_args.args[0])
        for folder, repo in [(cloud, "ci/fork"), (local, "ONEGAYI/shiyun-gacha")]:
            self.assertCountEqual([p.name for p in folder.iterdir()], [
                "family-unsigned.apk", "shiyun-base-1.2.0.sypack", "shiyun-pack-kit-v1.2.3.zip", "notes.md"])
            self.assertEqual(apk.read_bytes(), (folder / "family-unsigned.apk").read_bytes())
            self.assertEqual(base.read_bytes(), (folder / "shiyun-base-1.2.0.sypack").read_bytes())
            text = (folder / "notes.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("家庭版\n"))
            self.assertIn(f"https://github.com/{repo}/blob/v1.2.3/docs/pack-developer.md", text)
