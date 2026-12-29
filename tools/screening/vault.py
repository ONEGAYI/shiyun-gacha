"""本机样片库。历史目录只读，浏览器只拿到 ID 和相对位置。"""
from contextlib import contextmanager
from copy import deepcopy
from fractions import Fraction
import json
import math
import ntpath
import os
from pathlib import Path
import re
import stat
import subprocess
from tempfile import NamedTemporaryFile
from threading import RLock
from time import monotonic
from typing import BinaryIO
import uuid


FORMATS = {".mp4": ("mov", {"h264"}), ".webm": ("matroska", {"vp8", "vp9", "av1"})}
PACKET_LIMIT = 32768  # 同一次探测中含音频等其他轨道，不能把截断的列表用于逐帧定位
STABLE_SECONDS = 1
RETRY_SECONDS = 30
REPLACE_GRACE = 15


def _presentation_times(data, video):
    packets = data.get("packets", [])
    if not packets or len(packets) >= PACKET_LIMIT:
        return None
    try:
        origin = float(data["format"]["start_time"])
        times = [round(float(p["pts_time"]) - origin, 6) for p in packets
                 if p["stream_index"] == video["index"] and "D" not in p.get("flags", "")]
    except (KeyError, ValueError, TypeError):
        return None
    if not 1 <= len(times) <= 8192 or any(t < 0 or not math.isfinite(t) for t in times):
        return None
    return sorted(set(times))  # B 帧的解码顺序与显示顺序不同


def _probe(path: Path) -> dict:
    container, codecs = FORMATS[path.suffix.lower()]
    # ffprobe 将 QuickTime / MP4、Matroska / WebM 分别合并识别；先核对文件头。
    with path.open("rb") as source:
        header = source.read(256)
    if container == "mov":
        valid = header[4:8] == b"ftyp" and header[8:12].startswith(
            (b"iso", b"mp4", b"avc1", b"M4V ", b"dash", b"MSNV"))
    else:
        valid = header.startswith(b"\x1aE\xdf\xa3") and b"\x42\x82\x84webm" in header
    if not valid:
        raise ValueError("文件内容与扩展名不匹配，请选择 MP4 或 WebM 视频。")
    try:
        # 指定容器，避免伪装为视频的播放列表触发外部读取。
        raw = subprocess.check_output([
            os.getenv("FFPROBE", "ffprobe"), "-v", "error", "-protocol_whitelist", "file",
            "-f", container, "-read_intervals", f"%+#{PACKET_LIMIT}", "-show_entries",
            "format=duration,start_time:packet=stream_index,pts_time,flags:"
            "stream=index,codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate",
            "-of", "json", str(path),
        ], stderr=subprocess.DEVNULL, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(raw)
        streams = data["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        width, height = video["width"], video["height"]
        duration = float(data["format"]["duration"])
        rate = video.get("avg_frame_rate")
        fps = float(Fraction(rate if rate and rate != "0/0" else video["r_frame_rate"]))
        if (video["codec_name"] not in codecs or min(width, height, duration, fps) <= 0
                or not math.isfinite(duration)):
            raise ValueError
        return dict(width=width, height=height, duration=duration, fps=fps,
                    pts=_presentation_times(data, video),
                    audio=any(s["codec_type"] == "audio" for s in streams))
    except FileNotFoundError as exc:
        raise ValueError("找不到 ffprobe，请检查 FFPROBE 或 PATH。") from exc
    except (subprocess.SubprocessError, ValueError, KeyError, StopIteration, ZeroDivisionError) as exc:
        raise ValueError("无法读取视频，请使用 H.264 MP4 或 VP8、VP9、AV1 WebM。") from exc


class _UnsafeFile(ValueError):
    """链接等危险路径不可当作短暂写入故障。"""


def _check(path: Path):
    for part in (*reversed(path.parents), path):
        if part.is_symlink() or part.is_junction():
            raise _UnsafeFile("不能使用链接或目录联接。")


def _stat(path: Path):
    _check(path)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise _UnsafeFile("存在硬链接或不是普通文件。")
    if not info.st_size:
        raise ValueError("文件为空。")
    return info


def _stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def file_revision(info: os.stat_result) -> str:
    """编目与放映共用的文件版本，接受路径 stat 或已打开句柄的 fstat。"""
    return "-".join(f"{n:x}" for n in _stamp(info))


@contextmanager
def _file_errors():
    try:
        yield
    except OSError as exc:
        raise ValueError("文件操作失败，请检查磁盘空间、文件占用及读写权限。") from exc


def _filename(name):
    if (not isinstance(name, str) or not name.isprintable() or len(name) > 120
            or name.startswith((".", " ")) or any(c in name for c in "/\\:")
            or ntpath.isreserved(name) or Path(name).suffix.lower() not in FORMATS):
        raise ValueError("请使用不超过 120 字的安全文件名，含 .mp4 或 .webm 扩展名。")
    return name


def _move(source, target):
    _check(target)
    if target.exists() and source != target:
        raise ValueError("已有同名文件，请换个文件名。")
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        source.rename(target)  # Windows rename 不会覆盖已有文件
    else:
        os.link(source, target)
        source.unlink()


def _update(data):
    if not data or data.keys() - {"title", "version", "favorite"}:
        raise ValueError("只能编辑标题、版本和收藏。")
    result = dict(data)
    if "title" in data:
        title = data["title"]
        if not isinstance(title, str) or not title.isprintable() or not 1 <= len(title.strip()) <= 80:
            raise ValueError("标题需为 1–80 个可见字符。")
        result["title"] = title.strip()
    if "favorite" in data and not isinstance(data["favorite"], bool):
        raise ValueError("收藏状态无效。")
    if "version" in data:
        value = data["version"]
        if not isinstance(value, str) or not re.fullmatch(r"[Vv]?[0-9]{1,6}(?:\.[0-9]{1,3})?", value.strip()):
            raise ValueError("请填写版本号，例如 V16、V12.5 或 0.2。")
        version = value.strip().upper()
        result.update(version=version, order=int(Fraction(version.removeprefix("V")) * 1000))
    return result


class Vault:
    def __init__(self, art: Path, research: Path, temp: Path, library: Path):
        self._roots = (art, research, temp)
        self._library = library
        self._lock = RLock()
        self._index = library / "index.json"
        self._state = {}
        self._rows = {}
        self._paths = {}
        self._cache = {}
        self._pending = {}  # id -> (文件标识, 下次可探测时间, 上次失败原因)
        self._grace = {}  # 同名覆写从首次异常算起，不因不断写入而延长
        self.warnings = []
        self._refresh()

    @contextmanager
    def _index_lock(self):
        # 不锁 index.json 本身：原子替换会更换文件对象。独立锁随句柄关闭自动释放。
        lock = self._library / "index.lock"
        _check(lock)
        self._library.mkdir(parents=True, exist_ok=True)
        with lock.open("a+b") as handle:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            yield

    def _load(self):
        _check(self._index)
        if not self._index.exists():
            if self._state:
                raise ValueError("片库索引已丢失，请先恢复 index.json。")
            return {}
        _stat(self._index)
        state = json.loads(self._index.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or any(not isinstance(row, dict) for row in state.values()):
            raise ValueError("片库索引格式有误，请先恢复 index.json。")
        return state

    def _refresh(self, automatic=False):
        # 首次只看历史样片时不创建托管目录。
        _check(self._index)
        if not self._index.exists():
            self._state = self._load()
            self._scan(automatic)
            return
        with self._index_lock():
            self._state = self._load()
            self._scan(automatic)

    def reconcile(self) -> bool:
        """按当前磁盘和索引校准；只有对外清单发生变化才通知浏览器。"""
        with self._lock, _file_errors():
            previous = self._rows, self._paths, self.warnings
            self._refresh(automatic=True)
            return previous != (self._rows, self._paths, self.warnings)

    def _videos(self, root):
        import history

        try:
            _check(root)
            for path in sorted(root.iterdir()):
                if path == self._library:
                    continue
                if path.is_symlink() or path.is_junction():
                    self.warnings.append(f"{path.name}：已跳过链接。")
                elif path.is_dir():
                    if not history.skip_directory(path.name):
                        yield from self._videos(path)
                elif path.suffix.lower() in FORMATS:
                    yield path
        except (OSError, ValueError) as exc:
            self.warnings.append(f"{root.name}：{exc}")

    def _managed_path(self, id, state):
        name = _filename(state.get("filename"))
        if state.get("trashed"):
            return self._library / "trash" / f"{id}-{name}"
        return self._library / "media" / name

    def _record(self, id, path, state, key, info):
        import history

        stamp = _stamp(info)
        if id not in self._cache or self._cache[id][0] != stamp:
            media = _probe(path)
            if _stamp(_stat(path)) != stamp:
                raise ValueError("探测期间样片有变化，稍后重试。")
            self._cache[id] = stamp, media
        media = self._cache[id][1]
        if key is not None:
            detail = history.describe(key, media["duration"])
            if state.get("version", detail["version"]) != detail["version"]:
                detail = dict(detail, primary=False)
            state = {k: v for k, v in state.items()
                     if k in ("version", "order", "title", "favorite", "trashed")}
        else:
            detail = dict(primary=False)
        row = dict(favorite=False, trashed=False) | detail | state
        row.update(media, id=id, managed=key is None, filename=state.get("filename", path.name),
                   relative=key or path.relative_to(self._library).as_posix(),
                   size=info.st_size, mtime=info.st_mtime, revision=file_revision(info))
        return row

    def _candidates(self):
        import history

        for alias, root in history.sources(*self._roots):
            for path in self._videos(root):
                key = history.clip_key(alias, path.relative_to(root).as_posix())
                if key is not None:
                    id = uuid.uuid5(uuid.NAMESPACE_URL, key).hex
                    yield id, path, self._state.get(id, {}), key
        for id, state in self._state.items():
            if not re.fullmatch("m_[a-f0-9]{32}", id):
                continue
            try:
                path = self._managed_path(id, state)
                yield id, path, state, None
            except (OSError, ValueError) as exc:
                self.warnings.append(f"{state.get('filename')}：{exc}")

    def _scan(self, automatic=False):
        self.warnings = []
        rows, paths, pending, grace = {}, {}, {}, {}

        def hold(id, path, error=None):
            # 暂留的是选择和对比所需的旧行，不放行文件；path() 仍逐次核验。
            if (not automatic or self._paths.get(id) != path
                    or isinstance(error, (FileNotFoundError, _UnsafeFile))):
                return False
            now = monotonic()
            deadline = self._grace.get(id, now + REPLACE_GRACE)
            if now >= deadline:
                return False
            grace[id] = deadline
            rows[id], paths[id] = self._rows[id], self._paths[id]
            return True

        for id, path, state, key in self._candidates():
            label = key or state["filename"]
            try:
                info = _stat(path)
            except (OSError, ValueError) as exc:
                if not hold(id, path, exc):
                    self.warnings.append(f"{label}：{exc}")
                continue
            stamp = _stamp(info)
            if automatic and (id not in self._cache or self._cache[id][0] != stamp):
                # 拷贝可能保留旧的 mtime；只认本进程两次采样一致的文件。
                now = monotonic()
                wait = self._pending.get(id)
                if not wait or wait[0] != stamp:
                    wait = (stamp, now + STABLE_SECONDS, None)
                if now < wait[1]:
                    pending[id] = wait
                    if not hold(id, path) and wait[2]:
                        self.warnings.append(f"{label}：{wait[2]}")
                    continue
            try:
                rows[id] = self._record(id, path, state, key, info)
                paths[id] = path
            except (OSError, ValueError) as exc:
                retained = hold(id, path, exc)
                if not retained:
                    self.warnings.append(f"{label}：{exc}")
                retry = 6 if retained else RETRY_SECONDS
                pending[id] = (stamp, monotonic() + retry, str(exc))
        for id in self._rows.keys() - rows.keys():
            self._cache.pop(id, None)
        self._pending, self._grace = pending, grace
        self._rows, self._paths = rows, paths

    def items(self, refresh: bool = False) -> list[dict]:
        with self._lock, _file_errors():
            if refresh:
                self._refresh()
            return deepcopy(list(self._rows.values()))

    def path(self, id: str) -> Path:
        with self._lock, _file_errors():
            path = self._paths[id]
            try:
                if _stamp(_stat(path)) != self._cache[id][0]:
                    raise ValueError("样片文件已变化，请刷新片库。")
            except FileNotFoundError as exc:
                raise KeyError(id) from exc
            return path

    def _save(self, id, state):
        updated = self._state | {id: state}
        _check(self._index)
        self._library.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self._library, delete_on_close=False) as tmp:
            tmp.write(json.dumps(updated, ensure_ascii=False, indent=2).encode())
            tmp.close()
            os.replace(tmp.name, self._index)
        self._state = updated

    def _reserved(self, name, exclude=None):
        # 外部移走的文件仍保留记录；新导入不能复用同一位置，避免两个 ID 指向同一文件。
        return any(other.startswith("m_") and other != exclude and not entry.get("trashed")
                   and entry.get("filename", "").casefold() == name.casefold()
                   for other, entry in self._state.items())

    def _commit(self, id, state, source, key=None):
        expected = self._cache[id][0]
        with self._index_lock():
            latest = self._load()
            if latest.get(id) != self._state.get(id):
                raise ValueError("这部样片已在其他窗口修改，请刷新片库后重试。")
            if latest != self._state:
                self._state = latest
                self._scan(automatic=True)
            # 等锁或扫描其他样片期间，源文件也可能被同名替换。
            if _stamp(_stat(source)) != expected:
                raise ValueError("样片文件已变化，请刷新片库。")
            return self._apply(id, state, source, key)

    def _apply(self, id, state, source, key):
        path = self._managed_path(id, state) if key is None else source
        moving = str(source) != str(path)  # Windows 的 Path 比较忽略大小写
        if moving:
            if not state.get("trashed") and self._reserved(path.name, id):
                raise ValueError("片库中已有同名记录，请换个文件名。")
            _move(source, path)
        try:
            row = self._record(id, path, state, key, _stat(path))
            self._save(id, state)
        except Exception:
            if moving:
                _move(path, source)
            raise
        self._rows[id], self._paths[id] = row, path
        return deepcopy(row)

    def import_file(self, filename: str, version: str, source: BinaryIO, size: int) -> dict:
        name = Path(_filename(filename))
        state = dict(filename=filename, title=name.stem[:80], kind="试拍", note="本机导入",
                     poster=0, chapters=[], anchor=None, **_update(dict(version=version)))
        with _file_errors():
            return self._receive(state, source, size)

    def _receive(self, state, source, size):
        if type(size) is not int or not 0 < size <= 2 * 1024 ** 3:
            raise ValueError("请选择非空视频，单片不能超过 2 GiB。")
        _check(self._library)
        self._library.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self._library, suffix=Path(state["filename"]).suffix,
                                delete_on_close=False) as tmp:
            while size:
                chunk = source.read(min(1024 * 1024, size))
                if not chunk or len(chunk) > size:
                    raise ValueError("上传内容不完整，请重试。")
                tmp.write(chunk)
                size -= len(chunk)
            tmp.close()
            path = Path(tmp.name)
            media = _probe(path)
            with self._lock:
                id = "m_" + uuid.uuid4().hex
                self._cache[id] = _stamp(_stat(path)), media
                try:
                    return self._commit(id, state, path)
                except Exception:
                    del self._cache[id]
                    raise

    def _copy(self, row, path):
        media = self._library / "media"
        _check(media)
        name = Path(row["filename"])
        number = 1
        while True:
            suffix = " - 副本" + (str(number) if number > 1 else "") + name.suffix
            filename = _filename(name.stem[:120 - len(suffix)] + suffix)
            if not self._reserved(filename) and not (media / filename).exists():
                break
            number += 1
        state = {k: row[k] for k in ("version", "order", "kind", "poster", "chapters", "anchor", "note")}
        if "series" in row:
            state["series"] = row["series"]
        state.update(filename=filename, title=row["title"][:75] + " · 副本")
        with path.open("rb") as source:
            return self._receive(state, source, row["size"])

    def change(self, id: str, action: str, data: dict) -> dict:
        with self._lock, _file_errors():
            path = self.path(id)
            row = self._rows[id]
            if not isinstance(data, dict):
                raise ValueError("样片操作参数无效。")
            if action == "update":
                edits = _update(data)
            elif action == "copy" and not data:
                return self._copy(row, path)
            elif (row["managed"] and data.keys() == {"filename"}
                  and (action == "rename" or (action == "restore" and row["trashed"]))):
                name = _filename(data["filename"])
                if Path(name).suffix.lower() != path.suffix.lower():
                    raise ValueError("改名时请保留原扩展名。")
                edits = dict(filename=name)
                if action == "restore":
                    edits["trashed"] = False
            elif action in ("trash", "restore") and not data:
                edits = dict(trashed=action == "trash")
            else:
                raise ValueError("无效操作。只有托管样片可以改文件名。")
            key = None if row["managed"] else row["relative"]
            return self._commit(id, self._state.get(id, {}) | edits, path, key)
