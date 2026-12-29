"""发版与本机试演共用资产；发布入口须校验身份、版本与实际附件。"""
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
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
