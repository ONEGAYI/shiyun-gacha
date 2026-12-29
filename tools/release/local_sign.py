"""仓库外的 PKCS12 交给 Android SDK，签名后用已发行版本的公钥指纹复核。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from sign_android import required, verify_signed

# v0.9.0 公开证书的 SHA-256，不是文件摘要。更换此值影响覆盖升级。
RELEASE_CERT_SHA256 = "0a6fe5d3ee8c111eaeb485194458123d9518dab5aa99e81effc9806b950dddbe"


def windows_adapter(folder):
    windows = Path(required("SystemRoot"))
    compiler = windows / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    gac = windows / "Microsoft.NET/assembly/GAC_MSIL/System.Management.Automation"
    library = next(gac.glob("v4.0_3.0.0.0__*/System.Management.Automation.dll"), None)
    if not compiler.is_file() or not library:
        raise RuntimeError("需要 Windows PowerShell 5.1 和 .NET Framework 4.x，或省略 --credential 交互签名")
    adapter = folder / "SignWindows.exe"
    source = Path(__file__).with_name("SignWindows.cs").resolve()
    subprocess.run([compiler, "-nologo", "-codepage:65001", f"-r:{library}", f"-out:{adapter}",
                    source], check=True)
    return adapter


def run_signer(unsigned, signed, keystore, credential):
    java = Path(required("JAVA_HOME")) / "bin" / ("java.exe" if os.name == "nt" else "java")
    jar = Path(required("ANDROID_HOME")) / "build-tools/36.0.0/lib/apksigner.jar"
    if credential:
        if os.name != "nt":
            raise ValueError("--credential 只能在保存该凭据的 Windows 账户下使用")
        with tempfile.TemporaryDirectory(dir=unsigned.parent) as folder:
            subprocess.run([windows_adapter(Path(folder)), java, jar, keystore, credential,
                            unsigned, signed], check=True, stdin=subprocess.DEVNULL)
    else:
        if not sys.stdin.isatty():
            raise ValueError("请在交互终端签名，或在 Windows 指定 --credential")
        subprocess.run([java, "-jar", jar, "sign", "--ks", keystore, "--ks-type", "PKCS12",
                        "--v4-signing-enabled", "false", "--out", signed, unsigned], check=True)


def sign_local(unsigned, signed, keystore, credential):
    if signed.exists():
        raise FileExistsError(signed)
    run_signer(unsigned, signed, keystore, credential)
    verify_signed(signed, RELEASE_CERT_SHA256)
