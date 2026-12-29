"""用 Android SDK 签名并比对证书。只在独立的发布作业内接收密钥。"""
import argparse
import base64
import os
from pathlib import Path
import re
import subprocess
import tempfile


def required(key):
    value = os.environ.get(key)
    if not value:
        raise ValueError(f"签名环境缺少 {key}")
    return value


def java_command():
    home = os.environ.get("JAVA_HOME")
    if not home:
        return "java"
    return str(Path(home) / "bin" / ("java.exe" if os.name == "nt" else "java"))


def apksigner(*args):
    # 不把私钥内容和密码放到命令行。SDK 只需读取两项密码环境变量。
    env = os.environ.copy()
    env.pop("ANDROID_KEYSTORE_BASE64", None)
    tool = Path(required("ANDROID_HOME")) / "build-tools/36.0.0/lib/apksigner.jar"
    return subprocess.check_output([java_command(), "-jar", str(tool), *args], env=env,
                                   stdin=subprocess.DEVNULL, text=True, encoding="utf-8")


def verify_signed(signed, expected):
    report = apksigner("verify", "--verbose", "--print-certs", str(signed))
    fingerprints = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)$", report, re.M)
    if [v.lower() for v in fingerprints] != [expected]:
        raise ValueError("签名证书数量或指纹不符合 ANDROID_CERT_SHA256，停止发布")


def sign(source, dest):
    if dest.exists():
        raise FileExistsError(dest)
    alias = required("ANDROID_KEY_ALIAS")
    required("ANDROID_KEY_PASSWORD")
    required("ANDROID_KEYSTORE_PASSWORD")
    expected = required("ANDROID_CERT_SHA256").replace(":", "").strip().lower()
    if not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("ANDROID_CERT_SHA256 必须是发布证书的 SHA-256 指纹")
    encoded = required("ANDROID_KEYSTORE_BASE64")
    try:
        key = base64.b64decode("".join(encoded.split()), validate=True)
    except ValueError:
        raise ValueError("ANDROID_KEYSTORE_BASE64 不是合法的 Base64") from None
    if not key:
        raise ValueError("ANDROID_KEYSTORE_BASE64 为空")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as secret, tempfile.TemporaryDirectory(dir=dest.parent) as staging:
        store = Path(secret) / "release.keystore"
        store.write_bytes(key)
        signed = Path(staging) / "candidate.apk"
        apksigner("sign", "--ks", str(store), "--ks-key-alias", alias,
                  "--ks-pass", "env:ANDROID_KEYSTORE_PASSWORD", "--key-pass", "env:ANDROID_KEY_PASSWORD",
                  "--v4-signing-enabled", "false", "--out", str(signed), str(source))
        verify_signed(signed, expected)
        signed.replace(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("unsigned", type=Path)
    parser.add_argument("signed", type=Path)
    args = parser.parse_args()
    try:
        sign(args.unsigned, args.signed)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from None
