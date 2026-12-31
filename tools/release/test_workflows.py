"""发版结构约束：普通提交不拿密钥，发布只消费本次已验证的附件。"""
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow(name):
    return yaml.load((ROOT/".github/workflows"/name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def steps(job):
    return "\n".join(s.get("run","") for s in job["steps"])


def bash_path():
    if os.name == "nt":  # 避免调到 Windows 自带的 WSL 启动器
        return Path(shutil.which("git")).parent.parent / "usr/bin/bash.exe"
    return Path("/bin/bash")


class WorkflowTests(unittest.TestCase):
    def test_checks_are_shared_and_read_only(self):
        ci = workflow("ci.yml")
        self.assertEqual({"push","pull_request","workflow_dispatch","workflow_call"}, set(ci["on"]))
        for event in ("push", "pull_request"):
            self.assertEqual({"branches": ["main"]}, ci["on"][event])
        self.assertEqual({"contents":"read"},ci["permissions"])
        self.assertNotIn("secrets.",str(ci))
        commands = steps(ci["jobs"]["build"])
        for part in (":app:prepareBasePack",":app:testProbeUnitTest",":app:assembleProbe",
                     ":app:lintProbe","-PshiyunDistribution=true","tools/release/distribution.py check",
                     "tools/release/distribution.py stage"):
            self.assertIn(part,commands)
        self.assertEqual("CPU",ci["jobs"]["build"]["env"]["SHIYUN_RENDER_DEVICE"])

    def test_repository_docs_are_checked_on_every_build_path(self):
        job = workflow("ci.yml")["jobs"]["build"]
        self.assertNotIn("if", job)
        self.assertNotIn("continue-on-error", job)
        pipeline = job["steps"]
        setup = next(i for i, s in enumerate(pipeline) if s.get("uses", "").startswith("actions/setup-python@"))
        android = next(i for i, s in enumerate(pipeline) if s.get("uses", "").startswith("actions/setup-java@"))
        # 两条命令都要在纯文档、代码及完整构建上执行，失败必须中断。
        for command in ("python -B -m unittest -v tools.ci.test_doc_links tools.ci.test_doc_contracts",
                        "python -B tools/ci/doc_links.py"):
            with self.subTest(command=command):
                self.assertTrue(any(
                    step.get("run", "").strip() == command and
                    "if" not in step and "continue-on-error" not in step
                    for step in pipeline[setup + 1:android]
                ), command)

    def test_docs_validate_the_pack_guide_without_android_or_baking(self):
        ci = workflow("ci.yml")
        pipeline = ci["jobs"]["build"]["steps"]
        by_id = {s["id"]: s for s in pipeline if "id" in s}
        self.assertIn("scope", by_id)
        self.assertIn("tools/ci/scope.py", by_id["scope"]["run"])
        self.assertEqual("env.FULL_BUILD != 'true'", by_id["scope"]["if"])
        self.assertIn("workflow_dispatch", ci["jobs"]["build"]["env"]["FULL_BUILD"])
        # 不使用 paths-ignore：纯文档也要检查版本、日志和压缩包里的使用说明。
        check = next(s for s in pipeline if "distribution.py check" in s.get("run", ""))
        self.assertNotIn("if", check)
        self.assertEqual("steps.scope.outputs.docs_only == 'true'", by_id["guides"]["if"])
        for check in ("test_notes", "test_creator_kit"):
            self.assertIn(check, by_id["guides"]["run"])
        code = [s for s in pipeline if s.get("if") == "steps.scope.outputs.docs_only != 'true'"]
        self.assertTrue(any(s.get("uses", "").startswith("actions/setup-java@") for s in code))
        self.assertIn("sdkmanager", steps({"steps": code}))
        self.assertEqual("env.RELEASE_TAG != ''", by_id["upload"]["if"])

    def test_release_checks_mobile_factory_without_triggering_daily_bakes(self):
        pipeline = workflow("ci.yml")["jobs"]["build"]["steps"]
        daily = steps({"steps": [s for s in pipeline if s.get("if") != "env.FULL_BUILD == 'true'"]})
        full = steps({"steps": [s for s in pipeline if s.get("if") == "env.FULL_BUILD == 'true'"]})
        # SDK 外部配方和组包测试需要 Numba；日常用测试字体，只有完整构建使用制片楷体。
        self.assertIn("numpy Pillow numba", daily)
        self.assertIn("SHIYUN_CALLIGRAPHY=", daily)
        self.assertIn('test -r "$SHIYUN_CALLIGRAPHY"', full)
        for name in ("test_compact.py", "test_kitchen.py", "test_tray_core.py"):
            self.assertIn(name, daily)
        for name in ("test_catalog_stills.py", "test_mobile_trays.py", "test_tray_quality.py"):
            self.assertIn(name, full)
            self.assertNotIn(name, daily)
        for moved in ("test_*_real.py", "tools/fold/test_rice_real.py", "app/build/generated/dinner-bowl"):
            self.assertNotIn(moved, daily + full)

    def test_only_full_builds_can_make_production_assets(self):
        ci = workflow("ci.yml")
        pipeline = ci["jobs"]["build"]["steps"]
        full = [s for s in pipeline if s.get("if") == "env.FULL_BUILD == 'true'"]
        daily = steps({"steps": [s for s in pipeline if s not in full]})
        baking = steps({"steps": full})
        for part in ("apt-get", "download.blender.org", "tools/gust/test_live.py", ":app:prepareBasePack",
                     "tools/pack/egg_patterns.py", ":app:lintProbe", ":app:assembleProbe", "distribution.py stage"):
            self.assertIn(part, baking)
            self.assertNotIn(part, daily)
        self.assertLess(baking.index(":app:prepareBasePack"), baking.index(":app:testProbeUnitTest"))
        self.assertNotIn("shiyunCodeOnly", baking)
        real = next(s for s in full if ":app:testProbeUnitTest" in s.get("run", ""))
        for key in ("SHIYUN_BASE_PACK", "SHIYUN_EGG_PATTERN"):
            self.assertIn(key, real["env"])
        self.assertNotIn("SHIYUN_BAKED", real["env"])
        fast = next(s for s in pipeline if "-PshiyunCodeOnly" in s.get("run", ""))
        self.assertEqual("env.FULL_BUILD != 'true' && steps.scope.outputs.docs_only != 'true'", fast["if"])
        self.assertIn("-PshiyunDistribution=true -PshiyunCodeOnly :app:testProbeUnitTest", fast["run"])
        for part in ("unittest discover -s tools/release", "unittest discover -s tools/pack",
                     "tools/test_family_build.py"):
            self.assertIn(part, daily)
            self.assertIn(part, steps({"steps": [s for s in pipeline if s.get("if") in (
                "env.FULL_BUILD == 'true'", "steps.scope.outputs.docs_only != 'true'")]}))

    def test_offline_variant_checks_follow_plugin_resolution_on_both_routes(self):
        pipeline = workflow("ci.yml")["jobs"]["build"]["steps"]
        # test_family_build 在根项目用 --offline 读 AGP 图；空缓存时要先正常解析插件。
        for first in ("-PshiyunCodeOnly", ":app:prepareBasePack"):
            with self.subTest(first=first):
                warmup = next(s for s in pipeline if first in s.get("run", ""))
                self.assertNotIn("--offline", warmup["run"])
                graph = next(s for s in pipeline if "tools/test_family_build.py" in s.get("run", ""))
                self.assertEqual("steps.scope.outputs.docs_only != 'true'", graph["if"])
                self.assertLess(pipeline.index(warmup), pipeline.index(graph))

    def test_full_builds_require_an_explicit_source_before_preparing_the_locked_packs(self):
        ci = workflow("ci.yml")
        release = workflow("release.yml")
        for trigger in (ci["on"]["workflow_dispatch"], ci["on"]["workflow_call"],
                        release["on"]["workflow_dispatch"]):
            self.assertIn("inputs", trigger)
            source = trigger["inputs"]["official_url"]
            self.assertEqual("string", source["type"])
            self.assertEqual("true", source["required"])
            self.assertNotIn("default", source)
        self.assertEqual("${{ inputs.official_url }}", release["jobs"]["check"]["with"]["official_url"])
        job = ci["jobs"]["build"]
        self.assertEqual("${{ github.workspace }}/official", job["env"]["SHIYUN_OFFICIAL"])
        pipeline = job["steps"]
        fetch, = [s for s in pipeline if "OFFICIAL_URL" in s.get("env", {})]
        self.assertEqual("env.FULL_BUILD == 'true'", fetch["if"])
        self.assertEqual("${{ inputs.official_url }}", fetch["env"]["OFFICIAL_URL"])
        self.assertNotIn("continue-on-error", fetch)
        self.assertNotIn("${{", fetch["run"])
        prepare, = [s for s in pipeline if ":app:prepareBasePack" in s.get("run", "")]
        self.assertLess(pipeline.index(fetch), pipeline.index(prepare))
        # Python 路径是 Gradle 增量输入；GITHUB_ENV 从下一步起才生效。
        python, = [s for s in pipeline if "SHIYUN_PYTHON=" in s.get("run", "")]
        self.assertIn("GITHUB_ENV", python["run"])
        self.assertLess(pipeline.index(python), pipeline.index(prepare))
        self.assertNotIn("official.py pin", steps(job))

    def test_official_download_requires_seven_nonempty_files_from_the_requested_https_directory(self):
        job = workflow("ci.yml")["jobs"]["build"]
        scripts = [s["run"] for s in job["steps"] if "OFFICIAL_URL" in s.get("env", {})]
        self.assertEqual(1, len(scripts))
        # 只替换网络边界，运行工作流中实际的参数检查、目录创建和逐件下载。
        mock = """
        curl() {
          local dest= url=
          while (( $# )); do
            case "$1" in
              -o) dest=$2; shift ;;
              https://*) url=$1 ;;
            esac
            shift
          done
          [[ "$url" != */fail/* ]] || return 22
          [[ "$url" != */empty/plates.json ]] || { : > "$dest"; return; }
          printf '%s' "$url" > "$dest"
        }
        """
        bash = bash_path()
        files = ["base.sypack", "drinks-soups.sypack", "western.sypack", "catalog.json",
                 "catalog.csv", "plates.json", "bowl.json"]
        host = "https://test.invalid"
        for url in ("", "http://test.invalid", "file:///tmp", "https://name:key@test.invalid",
                    host + "/?token=invalid", host + "/fail", host + "/empty",
                    host + "/a/v1.2.3/", host + "/b/v1.2.3"):
            with self.subTest(url=url), TemporaryDirectory() as cwd:
                env = {k: os.environ[k] for k in ("SYSTEMROOT", "TMP", "TEMP") if k in os.environ}
                env.update(PATH=str(bash.parent), OFFICIAL_URL=url, SHIYUN_OFFICIAL="test release")
                result = subprocess.run([bash, "--noprofile", "--norc", "-c", mock + scripts[0]],
                                        env=env, cwd=cwd, capture_output=True)
                if not url.rstrip("/").endswith("v1.2.3"):
                    self.assertNotEqual(0, result.returncode)
                    continue
                self.assertEqual(0, result.returncode, result.stderr)
                dest = Path(cwd) / env["SHIYUN_OFFICIAL"]
                self.assertEqual({name: url.rstrip("/") + "/" + name for name in files},
                                 {item.name: item.read_text() for item in dest.iterdir()})

    def test_full_ci_supplies_all_three_packs_to_python_and_android_tests(self):
        pipeline = workflow("ci.yml")["jobs"]["build"]["steps"]
        full = [s for s in pipeline if s.get("if") == "env.FULL_BUILD == 'true'"]
        for marker in ("unittest discover -s tools/pack", ":app:testProbeUnitTest"):
            real = next(s for s in full if marker in s.get("run", ""))
            for key, slug in [("SHIYUN_BASE_PACK", "base"), ("SHIYUN_DRINKS_SOUPS_PACK", "drinks-soups"),
                              ("SHIYUN_WESTERN_PACK", "western")]:
                with self.subTest(marker=marker, key=key):
                    self.assertEqual("${{ github.workspace }}/app/build/packs/" + slug + ".sypack",
                                     real["env"].get(key))

    def test_cache_is_only_for_daily_dependencies(self):
        ci = workflow("ci.yml")
        pipeline = ci["jobs"]["build"]["steps"]
        java = next(s for s in pipeline if s.get("uses", "").startswith("actions/setup-java@"))
        self.assertIn("'gradle'", java["with"]["cache"])
        for setup in (s for s in pipeline if "cache" in s.get("with", {})):
            self.assertIn("steps.scope.outputs.docs_only == 'false'", setup["with"]["cache"])
        self.assertFalse(any(s.get("uses", "").startswith("actions/cache@") for s in pipeline))
        self.assertIn("github.event.pull_request.number", ci["concurrency"]["group"])
        self.assertIn("github.run_id", ci["concurrency"]["group"])
        self.assertEqual("${{ github.event_name == 'pull_request' }}", ci["concurrency"]["cancel-in-progress"])

    def test_android_sdk_uses_installed_components_without_path(self):
        build = workflow("ci.yml")["jobs"]["build"]
        commands = steps(build)
        self.assertNotRegex(commands, r"(?m)^\s*sdkmanager\s")
        for name in ("platforms/android-36/android.jar", "build-tools/35.0.0/aapt2",
                     "build-tools/36.0.0/lib/apksigner.jar"):
            self.assertIn(name, commands)
        self.assertIn('"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"', commands)

    def test_release_is_manual_and_checks_before_baking_and_publishing(self):
        release = workflow("release.yml")
        self.assertEqual({"workflow_dispatch"}, set(release["on"]))
        self.assertEqual({"official_url"}, set(release["on"]["workflow_dispatch"]["inputs"]))
        self.assertEqual("android-release",release["concurrency"]["group"])
        self.assertEqual("false",release["concurrency"]["cancel-in-progress"])
        self.assertEqual({"contents": "read"}, release["permissions"])
        jobs = release["jobs"]
        gate = jobs["preflight"]
        self.assertNotIn("permissions", gate)
        self.assertNotIn("secrets.", str(gate))
        self.assertEqual("preflight", jobs["check"]["needs"])
        self.assertNotIn("if", jobs["check"])
        self.assertEqual("./.github/workflows/ci.yml",jobs["check"]["uses"])
        self.assertEqual("${{ github.ref_name }}", jobs["check"]["with"]["release_tag"])
        self.assertNotIn("secrets",jobs["check"])
        publish = jobs["publish"]["steps"]
        self.assertIn(gate["steps"][0], publish[:-1])
        self.assertIn("gh release create", publish[-1]["run"])

    def test_preflight_rejects_wrong_refs_moved_tags_existing_releases_and_api_errors(self):
        jobs = workflow("release.yml")["jobs"]
        self.assertIn("preflight", jobs)
        # 预检与公开前复检共用这一步；分别以两个作业的身份执行。
        script = jobs["preflight"]["steps"][0]["run"]
        # 运行实际 Bash 预检，用函数替代 gh，不继承用户的令牌或配置。
        mock = """
        gh() {
          local selector='.object | .type + ":" + .sha'
          case "$*" in
            "api repos/test/repo/git/ref/tags/$GITHUB_REF_NAME --jq $selector") echo "$REF_OBJECT" ;;
            "api repos/test/repo/git/tags/$TAG_SHA --jq $selector") echo "$TAG_TARGET" ;;
            "api repos/test/repo/releases?per_page=100 --paginate --jq .[] | [.draft, .tag_name] | @tsv")
              echo "$RELEASES"; return "$LIST_STATUS" ;;
            *) echo "unexpected gh $*" >&2; return 2 ;;
          esac
        }
        """
        bash = bash_path()
        head, tag_sha, moved = "a" * 40, "b" * 40, "c" * 40
        with TemporaryDirectory() as cwd:
            def run(ref="refs/tags/v1.2.3", target=f"commit:{head}", peeled="", releases="", status=0,
                    job="preflight", drafts=""):
                rows = [f"false\t{name}" for name in releases.splitlines()]
                rows.extend(f"true\t{name}" for name in drafts.splitlines())
                env = {k: os.environ[k] for k in ("SYSTEMROOT", "TMP", "TEMP") if k in os.environ}
                env.update(PATH=str(bash.parent), GITHUB_REPOSITORY="test/repo", GITHUB_SHA=head,
                           GITHUB_JOB=job, GITHUB_REF=ref, GITHUB_REF_NAME=ref.split("/", 2)[2],
                           REF_OBJECT=target, TAG_SHA=tag_sha, TAG_TARGET=peeled,
                           RELEASES="\n".join(rows), LIST_STATUS=str(status))
                return subprocess.run([bash, "--noprofile", "--norc", "-c", mock + script],
                                      env=env, cwd=cwd, capture_output=True)

            for ref in ("refs/heads/main", "refs/heads/v1.2.3", "refs/tags/v01.2.3",
                        "refs/tags/v1x2x3", "refs/tags/v1.2.3-rc1"):
                with self.subTest(ref=ref):
                    self.assertNotEqual(0, run(ref).returncode)
            for target, peeled in ((f"commit:{moved}", ""), (f"tree:{head}", ""),
                                   (f"tag:{tag_sha}", f"commit:{moved}"),
                                   (f"tag:{tag_sha}", f"blob:{head}"),
                                   (f"tag:{tag_sha}", f"tag:{head}")):
                with self.subTest(target=target, peeled=peeled):
                    self.assertNotEqual(0, run(target=target, peeled=peeled).returncode)
            self.assertNotEqual(0, run(releases="v1.2.2\nv1.2.3\nv1.2.30").returncode)
            self.assertNotEqual(0, run(releases="v1.2.2", status=1).returncode)
            for target, peeled in ((f"commit:{head}", ""), (f"tag:{tag_sha}", f"commit:{head}")):
                with self.subTest(target=target):
                    valid = run(target=target, peeled=peeled, releases="v1.2.30\nv1x2x3")
                    self.assertEqual(0, valid.returncode, valid.stderr)

            # 云端烘焙期间，本地途径可能已先发新版；公开前必须重查版本顺序。
            for newer in ("v1.2.30", "v1.3.0", "v1.10.0", "v2.0.0"):
                with self.subTest(newer=newer):
                    result = run(job="publish", releases=f"v0.9.0\n{newer}\nv1.0.0")
                    self.assertNotEqual(0, result.returncode)
                    self.assertIn(newer.encode(), result.stdout)
            self.assertNotEqual(0, run(job="publish", drafts="v1.2.3").returncode)
            valid = run("refs/tags/v1.10.2", job="publish", drafts="v1.11.0",
                        releases="v1.9.50\nv2.0.0-rc1\nv02.0.0")
            self.assertEqual(0, valid.returncode, valid.stderr)

    def test_secrets_are_isolated_and_release_consumes_verified_files(self):
        jobs = workflow("release.yml")["jobs"]
        self.assertEqual("check",jobs["sign"]["needs"])
        self.assertEqual("android-release",jobs["sign"]["environment"])
        self.assertEqual({"contents":"read"},jobs["sign"]["permissions"])
        self.assertNotIn("gradle",steps(jobs["sign"]))
        secret_steps = [s for s in jobs["sign"]["steps"] if "secrets." in str(s)]
        self.assertEqual(1,len(secret_steps))
        self.assertIn("sign_android.py",secret_steps[0]["run"])
        self.assertIn("candidate/notes.md", steps(jobs["sign"]))
        publish = jobs["publish"]
        self.assertEqual("sign",publish["needs"])
        self.assertEqual({"contents":"write"},publish["permissions"])
        self.assertNotIn("secrets.",str(publish))
        command = steps(publish)
        for option in ("gh release create", "--verify-tag","--notes-file notes.md", ".sypack", ".apk", ".zip"):
            self.assertIn(option,command)
        self.assertNotIn("--clobber",command)
        self.assertNotIn("gradle",command)

    def test_external_actions_pinned_to_commits(self):
        for name in ("release.yml", "ci.yml"):
            for job in workflow(name)["jobs"].values():
                for step in job.get("steps",[]):
                    if "uses" in step and not step["uses"].startswith("./"):
                        self.assertRegex(step["uses"],r"^actions/[\w-]+@[0-9a-f]{40}$")

    def test_cloud_handoff_and_publication_require_exactly_one_of_each_official_pack(self):
        # 只跑复制和上传两段 Bash；gh 仅回显实参，不读取令牌、不签名、不联网。
        jobs = workflow("release.yml")["jobs"]
        copy = next(s["run"] for s in jobs["sign"]["steps"] if "candidate/notes.md" in s.get("run", ""))
        publish = jobs["publish"]["steps"][-1]
        self.assertEqual("signed", publish["working-directory"])
        bash = bash_path()
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "TMP", "TEMP") if key in os.environ}
        env.update(PATH=str(bash.parent), GITHUB_REPOSITORY="test/repo", TAG="v1.2.3")

        def run(cwd, script):
            return subprocess.run([bash, "--noprofile", "--norc", "-c", "gh() { printf '%s\\n' \"$@\"; }\n" + script],
                                  cwd=cwd, env=env, capture_output=True, encoding="utf-8")

        root = Path(self.enterContext(TemporaryDirectory()))
        candidate, signed = root / "candidate", root / "signed"
        candidate.mkdir()
        signed.mkdir()
        apk = "shiyun-v1.2.3.apk"
        base, drinks, western = "shiyun-base-1.3.0.sypack", "shiyun-drinks-soups-1.0.1.sypack", "shiyun-western-1.0.0.sypack"
        kit = "shiyun-pack-kit-v1.2.3.zip"
        files = [base, drinks, western, kit, "notes.md"]
        for name in [*files, "family-unsigned.apk", "diagnostics.txt"]:
            (candidate / name).write_bytes(name.encode())
        (signed / apk).write_bytes(b"verified")
        result = run(root, copy)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertCountEqual([apk, *files], [f.name for f in signed.iterdir()])
        for name in files:
            self.assertEqual(name.encode(), (signed / name).read_bytes())
        result = run(signed, publish["run"])
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(["release", "create", "v1.2.3", "--repo", "test/repo", "--verify-tag", "--title",
                          "食运降临 v1.2.3", "--notes-file", "notes.md", apk, base, drinks, western, kit],
                         result.stdout.splitlines())
        for remove, add in [(drinks, None), (western, "shiyun-western-1.0-rc.sypack"),
                            (None, "shiyun-drinks-soups-1.0.0.sypack"), (None, "shiyun-extra-1.0.0.sypack"),
                            (western, western)]:
            with self.subTest(remove=remove, add=add):
                if remove:
                    (signed / remove).unlink()
                if add:
                    (signed / add).write_bytes(b"" if add == remove else b"extra")
                result = run(signed, publish["run"])
                self.assertNotEqual(0, result.returncode)
                self.assertNotIn("release", result.stdout)
                if add:
                    (signed / add).unlink()
                if remove:
                    (signed / remove).write_bytes(remove.encode())
