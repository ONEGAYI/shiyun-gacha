"""在各自的交付目录中生成非私密成品，不把工作目录的访问权限带给接收者。"""
from collections.abc import Mapping
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import tempfile


def _stage(target, source, cleanup):
    # Windows 同卷移动会保留原文件的 ACL；新文件必须直接生在最终父目录。
    fd, name = tempfile.mkstemp(dir=target.parent, prefix=".handoff-", suffix=".tmp")
    pending = Path(name)
    cleanup.callback(pending.unlink, missing_ok=True)
    with os.fdopen(fd, "wb") as out:
        if isinstance(source, bytes):
            out.write(source)
        else:
            with source.open("rb") as src:
                shutil.copyfileobj(src, out)
    return pending


def publish_files(files: Mapping[Path, Path | bytes | None]) -> None:
    """按目标路径 → 已验文件或字节交付；None 移除旧件。输入文件由调用方管理。"""
    with ExitStack() as cleanup, ExitStack() as rollback:
        pending = {}
        for target, source in files.items():
            if target.is_symlink() or target.is_junction() or (target.exists() and not target.is_file()):
                raise ValueError(f"{target}：交付目标须为普通文件")
            if source is None:
                if target.exists():
                    pending[target] = None
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                pending[target] = _stage(target, source, cleanup)
        for target, candidate in pending.items():
            # 旧件原位保留到替换成功；备份也从同一个目录继承权限。
            previous = None
            if target.exists():
                backup = cleanup.enter_context(ExitStack())
                previous = _stage(target, target, backup)
            if candidate is None:
                target.unlink()
            else:
                candidate.replace(target)
            if previous is None:
                rollback.callback(target.unlink, missing_ok=True)
            else:
                rollback.callback(previous.replace, target)
                # 回滚逆序执行。先取消备份清理，若原位恢复也受阻，仍可取回旧件。
                rollback.callback(backup.pop_all)
        rollback.pop_all()
