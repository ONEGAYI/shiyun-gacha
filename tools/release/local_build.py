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


def build(tag: str, output: Path, offline: bool, *, check_legacy: bool = False) -> None:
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

    # 整包只做兼容验收，移除终端遗留的目录、锁及旧版逐包覆盖路径。
    for key in ("SHIYUN_PACK_DIR", "SHIYUN_OFFICIAL_LOCK", "SHIYUN_BASE_PACK",
                "SHIYUN_DRINKS_SOUPS_PACK", "SHIYUN_WESTERN_PACK"):
        env.pop(key, None)
    prepare = [":app:prepareMarketAssets"]
    if check_legacy:
        prepare.append(":app:prepareBasePack")
    run(*gradle, *prepare)
    run(*python, "-m", "unittest", "discover", "-s", "tools/release", "-p", "test_*.py", "-v")
    for test in ("test_compact.py", "test_kitchen.py", "test_tray_core.py", "test_catalog_stills.py",
                 "test_mobile_trays.py", "test_tray_quality.py"):
        run(*python, "-m", "unittest", "discover", "-s", "tools/breakfast", "-p", test, "-v")
    # egg_patterns.py 只收空目录。预演和正式发布各自生成测试用的蛋纹，不动旧文件。
    with TemporaryDirectory(prefix="shiyun-patterns-") as patterns:
        run(*python, "tools/pack/egg_patterns.py", patterns)
        env = dict(env, SHIYUN_MARKET_ASSETS=str(dist.BUILD / "generated/market/assets/market"),
                   SHIYUN_EGG_PATTERN=str(Path(patterns) / "shiyun-red.sypack"))
        if check_legacy:
            env.update(SHIYUN_PACK_DIR=str(dist.BUILD / "packs"),
                       SHIYUN_OFFICIAL_LOCK=str(dist.ROOT / "art/official.lock.json"))
        run(*python, "-m", "unittest", "discover", "-s", "tools/pack", "-p", "test_*.py", "-v")
        run(*python, "tools/test_family_build.py", "-v")
        # 实包来自环境变量，不在单测任务的增量输入里。只重跑单测，三餐和食器复用 Gradle 任务图。
        run(*gradle, ":app:testProbeUnitTest", "--rerun", ":app:lintProbe", ":app:assembleProbe")
    dist.stage(version, code, tag, output=output, repo="ONEGAYI/shiyun-gacha")
