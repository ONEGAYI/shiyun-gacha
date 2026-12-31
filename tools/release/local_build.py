"""从已检出的正式标签构建未签名家庭版；不联网核对远端或接触签名。"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import distribution as dist
import notes


def check_source(tag: str) -> str:
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none"],
        cwd=dist.ROOT)
    if status:
        raise ValueError("发行工作树必须干净，请检查 git status（包括未跟踪文件）")
    commit = dist.check_tag(dist.ROOT, tag, *dist.app_version())
    notes.release_notes((dist.ROOT / notes.CHANGELOG).read_text(encoding="utf-8-sig"), tag)
    return commit


def build(tag: str, output: Path, offline: bool) -> None:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"不覆盖已有发行目录：{output}")
    if not os.environ.get("ANDROID_HOME"):
        raise ValueError("请设置 ANDROID_HOME 并准备 Build Tools 36.0.0")
    version, code = dist.app_version()
    python = [sys.executable, "-B"]
    wrapper = dist.ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
    gradle = [wrapper, "--no-daemon", "--console=plain", "-PshiyunDistribution=true"]
    if offline:
        gradle.append("--offline")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    env.setdefault("SHIYUN_PYTHON", sys.executable)

    def run(*argv):
        subprocess.run(argv, cwd=dist.ROOT, env=env, check=True)

    run(*python, "-m", "unittest", "discover", "-s", "tools/release", "-p", "test_*.py", "-v")
    for test in ("test_compact.py", "test_*_real.py", "test_mobile_trays.py", "test_tray_quality.py"):
        run(*python, "-m", "unittest", "discover", "-s", "tools/breakfast", "-p", test, "-v")
    run(*gradle, ":app:prepareBasePack")
    # 复用本次手机包的成品；只检查米粒与饭面的贴合，不再导出或烘焙。
    run(env.get("BLENDER", "blender"), "-b", "--factory-startup", "--disable-autoexec", "-noaudio",
        "-t", "2", "--python-exit-code", "1", "-P", "tools/fold/test_rice_real.py",
        "--", "app/build/generated/dinner-bowl/assets/feast/mesh")
    # egg_patterns.py 只收空目录。预演和正式发布各自生成测试用的蛋纹，不动旧文件。
    with TemporaryDirectory(prefix="shiyun-patterns-") as patterns:
        run(*python, "tools/pack/egg_patterns.py", patterns)
        env = dict(env, SHIYUN_BASE_PACK=str(dist.BUILD / "packs/base.sypack"),
                   SHIYUN_DRINKS_SOUPS_PACK=str(dist.BUILD / "packs/drinks-soups.sypack"),
                   SHIYUN_WESTERN_PACK=str(dist.BUILD / "packs/western.sypack"),
                   SHIYUN_EGG_PATTERN=str(Path(patterns) / "shiyun-red.sypack"),
                   SHIYUN_BAKED=str(dist.BUILD / "generated"))
        run(*python, "-m", "unittest", "discover", "-s", "tools/pack", "-p", "test_*.py", "-v")
        run(*python, "tools/test_family_build.py", "-v")
        # 实包来自环境变量，不在单测任务的增量输入里。只重跑单测，三餐和食器复用 Gradle 任务图。
        run(*gradle, ":app:testProbeUnitTest", "--rerun", ":app:lintProbe", ":app:assembleProbe")
    dist.stage(version, code, tag, output=output, repo="ONEGAYI/shiyun-gacha")
