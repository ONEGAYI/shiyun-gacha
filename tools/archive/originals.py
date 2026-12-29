"""离线归档或还原食运降临的七份历史制作原件。"""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import stat
import zipfile
import zlib


ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 16 * 1024 * 1024  # 按件限制，避免错误的归档耗尽内存。
ORIGINALS = (
    "art/gust/d.png",
    "art/celestial/hand.png",
    "art/audio/skyguest.wav",
    "art/fold/04.png",
    "art/audio/hand-fold.wav",
    "art/audio/score.wav",
    "art/audio/air.wav",
)


def original(root, name):
    path = root
    for part in Path(name).parts:
        if path.is_symlink() or path.is_junction() or (path.exists() and not path.is_dir()):
            raise ValueError(f"{path}：需为普通目录，不能经链接或联接点读写原件")
        path = path / part
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f"{path}：原件必须是普通文件")
    return path


def read_file(stream, name):
    with stream:
        data = stream.read(MAX_BYTES + 1)
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError(f"{name}：文件为空或超过 16 MiB")
    return data


def manifest(files):
    # 固定清单顺序与编码，校验时不把外部 JSON 的键当成文件路径。
    records = {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
               for name, data in files.items()}
    return (json.dumps({"format": 1, "files": records}, indent=2) + "\n").encode()


def new_file(path, rollback):
    """独占创建；只登记本次确实创建的目录和文件，出错时倒序撤回。"""
    directories = []
    for parent in path.parents:
        if parent.exists():
            break
        directories.append(parent)
    for parent in reversed(directories):
        parent.mkdir()
        rollback.callback(parent.rmdir)
    output = path.open("xb")
    rollback.callback(path.unlink)
    return output


def create(archive, root):
    if archive.suffix.lower() != ".zip":
        raise ValueError("请将归档保存为仓库外的 .zip 文件")
    files = {name: read_file(original(root, name).open("rb"), name) for name in ORIGINALS}
    with ExitStack() as rollback:
        with new_file(archive, rollback) as output, zipfile.ZipFile(output, "w") as bundle:
            for name, data in files.items():
                bundle.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_DEFLATED)
            bundle.writestr(zipfile.ZipInfo("manifest.json"), manifest(files))
        rollback.pop_all()
    print(f"已归档 {len(files)} 份原件：{archive}")


def read_archive(archive):
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        # 检查未经平台路径转换的原始名称，包括重复项。
        if sorted(entry.orig_filename for entry in entries) != sorted((*ORIGINALS, "manifest.json")):
            raise ValueError("ZIP 必须恰好包含原路径的七份原件和 manifest.json，不可缺少、增加或重名")
        for entry in entries:
            if stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG):
                raise ValueError(f"{entry.filename}：只接受普通文件")
            if entry.flag_bits & 1 or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError(f"{entry.filename}：只接受未加密的存储或 Deflate 条目")
        files = {name: read_file(bundle.open(name), name) for name in ORIGINALS}
        if read_file(bundle.open("manifest.json"), "manifest.json") != manifest(files):
            raise ValueError("原件与归档清单不符，请检查 ZIP 或换用另一份备份")
        return files


def restore(archive, root):
    files = read_archive(archive)
    missing = {}
    for name, data in files.items():
        path = original(root, name)
        if not path.exists():
            missing[path] = data
        elif path.stat().st_size != len(data) or path.read_bytes() != data:
            raise ValueError(f"{path}：已有文件内容不同，请换用干净目录，不覆盖本地原件")
    with ExitStack() as rollback:
        for path, data in missing.items():
            with new_file(path, rollback) as output:
                output.write(data)
        rollback.pop_all()
    print(f"已还原 {len(missing)} 份，已有 {len(files) - len(missing)} 份相同原件：{root}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "restore"), help="create 归档，restore 还原")
    parser.add_argument("archive", type=Path, metavar="ARCHIVE.zip")
    parser.add_argument("--root", type=Path, default=ROOT, help="原件所在或要还原到的源码树，默认当前脚本所属仓库")
    args = parser.parse_args()
    try:
        if args.action == "create":
            create(args.archive, args.root)
        else:
            restore(args.archive, args.root)
    except (OSError, ValueError, zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
