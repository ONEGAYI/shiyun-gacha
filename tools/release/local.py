"""在原标签本机构建。默认只准备未签名资料，只有 --publish 才签名并公开。"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from local_build import build, check_source
from local_publish import preflight, publish
from local_sign import sign_local

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/pack"))
from handoff import publish_files


def external_file(path):
    path = path.resolve(strict=True)
    if path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError("签名材料必须是仓库外部的文件")
    return path


def run(argv=None):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("tag", help="已经进入 main 的标签，如 v1.2.3")
    p.add_argument("--offline", action="store_true", help="只让 Gradle 使用本机缓存")
    p.add_argument("--check-legacy", action="store_true", help="额外核对锁定的整包和出厂报告，运行旧包兼容测试")
    p.add_argument("--publish", action="store_true", help="正式签名并发布 APK 和制作套件")
    p.add_argument("--keystore", type=Path, help="仓库外的正式 PKCS12 文件")
    p.add_argument("--credential", type=Path, help="可选，当前 Windows 账户加密保存的 PSCredential XML")
    args = p.parse_args(argv)
    if args.publish and not args.keystore:
        p.error("--publish 需要 --keystore")
    if not args.publish and (args.keystore or args.credential):
        p.error("预演不接收任何签名参数")
    key = external_file(args.keystore) if args.keystore else None
    credential = external_file(args.credential) if args.credential else None
    commit = check_source(args.tag)
    parent = ROOT / "build"
    preview = parent / "distribution"
    if args.publish:
        preflight(args.tag, commit)
    elif preview.exists() or preview.is_symlink():
        raise FileExistsError(f"{preview} 已存在，请先核对上次产物，不自动覆盖")

    parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent, prefix="release-") as folder:
        output = Path(folder) / "candidate"
        build(args.tag, output, args.offline, check_legacy=args.check_legacy)
        if check_source(args.tag) != commit:
            raise RuntimeError("构建时检出内容发生变化，停止发布")
        if not args.publish:
            # 最后才公开预演目录，构建失败或来源变化都不能留下看似完整的包。
            if preview.exists() or preview.is_symlink():
                raise FileExistsError(f"{preview} 已由其他任务生成")
            # 在目标目录内创建成品，避免 Windows 同卷移动保留受限暂存区的 ACL。
            preview.mkdir()
            try:
                publish_files({preview / path.name: path for path in output.iterdir()})
            except (OSError, ValueError):
                preview.rmdir()
                raise
            print(f"预演完成，未签名、未上传：{preview}")
            return

        unsigned = output / "family-unsigned.apk"
        signed = output / f"shiyun-{args.tag}.apk"
        sign_local(unsigned, signed, key, credential)
        unsigned.unlink()
        print(publish(args.tag, commit, output))


if __name__ == "__main__":
    # 本地不继承云端的签名变量；不要把签名材料传给 Gradle、Blender 或 gh。
    for variable in ("ANDROID_KEYSTORE_BASE64", "ANDROID_KEYSTORE_PASSWORD",
                     "ANDROID_KEY_PASSWORD", "ANDROID_KEY_ALIAS"):
        os.environ.pop(variable, None)
    try:
        run()
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"本地发行未完成：{error}") from None
