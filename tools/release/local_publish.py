"""只向官方仓库发布已验签的 APK、官方包和制作套件；结果不明时由维护者核对。"""
import json
import os
from pathlib import Path
import re
import subprocess

from distribution import VERSION


REPO = "ONEGAYI/shiyun-gacha"
SHA = r"[0-9a-f]{40}"


def _gh(*args, cwd=None):
    env = {k: os.environ[k] for k in os.environ if not k.upper().startswith("ANDROID_KEY")}
    return subprocess.run(["gh", *args], cwd=cwd, env=env, check=True, encoding="utf-8",
                          stdin=subprocess.DEVNULL, capture_output=True).stdout


def _api(path, *options):
    return json.loads(_gh("api", "--hostname", "github.com", f"repos/{REPO}{path}", *options))


def _commit(ref):
    # 显式区分同名分支和标签。git tag -a 创建的引用先指向标签对象。
    data = _api(f"/git/ref/{ref}")
    if data["ref"] != f"refs/{ref}":
        raise RuntimeError(f"远端返回的引用不是 refs/{ref}")
    obj = data["object"]
    if ref.startswith("tags/") and obj["type"] == "tag" and re.fullmatch(SHA, obj["sha"]):
        annotation = _api("/git/tags/" + obj["sha"])
        if annotation["sha"] != obj["sha"]:
            raise RuntimeError(f"远端 {ref} 的标签对象不一致")
        obj = annotation["object"]
    if obj["type"] != "commit" or not re.fullmatch(SHA, obj["sha"]):
        raise RuntimeError(f"无法确认远端 {ref} 指向的提交")
    return obj["sha"]


def _check_tag(tag, commit):
    if _commit("tags/" + tag) != commit:
        raise RuntimeError(f"远端标签 {tag} 与本地提交不一致")


def preflight(tag: str, commit: str) -> None:
    if not re.fullmatch("v" + VERSION, tag) or not re.fullmatch(SHA, commit):
        raise ValueError("正式发布需要 vX.Y.Z 标签和完整提交号")
    try:
        repo = _api("")
        if repo["full_name"] != REPO or repo["private"] is not False:
            raise RuntimeError(f"发布目标必须是公开仓库 {REPO}")
        # 只读访问看不到草稿，不能将空列表当作未发布。
        if repo["permissions"]["push"] is not True:
            raise RuntimeError(f"需要 {REPO} 的写权限才能核对草稿")
        _check_tag(tag, commit)
        main = _commit("heads/main")
        if main != commit:
            comparison = _api(f"/compare/{commit}...{main}")
            if comparison["status"] != "ahead" or comparison["merge_base_commit"]["sha"] != commit:
                raise RuntimeError(f"远端 main 未包含 {tag} 对应的提交")

        pages = _api("/releases?per_page=100", "--paginate", "--slurp")
        if not isinstance(pages, list) or not pages or not all(isinstance(p, list) for p in pages):
            raise RuntimeError("无法确认远端发行列表")
        for page in pages:
            for release in page:
                name, draft = release["tag_name"], release["draft"]
                if not isinstance(name, str) or not name or type(draft) is not bool:
                    raise RuntimeError("无法确认远端发行或草稿的标签")
                if name == tag:
                    state = "已有草稿" if draft else "已发布"
                    raise RuntimeError(f"{tag} {state}，停止发布，请人工核对")
    except (KeyError, TypeError, ValueError, subprocess.CalledProcessError) as error:
        raise RuntimeError(f"无法核实 {REPO} 的发布条件：{error}") from error


def _delivery(tag, output):
    names = {path.name for path in output.iterdir()}
    base = next((n for n in names if re.fullmatch(rf"shiyun-base-{VERSION}\.sypack", n)), None)
    assets = (f"shiyun-{tag}.apk", base, f"shiyun-pack-kit-{tag}.zip")
    if not base or names != {"notes.md", *assets}:
        raise ValueError(f"发布目录只能有 notes.md、{tag} 正式 APK、一份官方包和对应制作套件")
    for name in names:
        path = output / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"发布文件 {name} 必须是非空普通文件")
    notes = (output / "notes.md").read_text(encoding="utf-8")
    if not notes.strip():
        raise ValueError("发布说明为空")
    return notes, {name: (output / name).stat().st_size for name in assets}


def _verify(tag, title, url, notes, sizes):
    release = _api(f"/releases/tags/{tag}")
    published = release["published_at"]
    if (release["tag_name"] != tag or release["name"] != title or release["html_url"] != url
            or release["draft"] is not False or release["prerelease"] is not False
            or not isinstance(published, str) or not published.strip()):
        raise RuntimeError("回读的不是预期的正式发行")
    body = release["body"]
    if not isinstance(body, str) or body.replace("\r\n", "\n").rstrip("\n") != notes.rstrip("\n"):
        raise RuntimeError("远端发布说明与 notes.md 不一致")
    assets = release["assets"]
    if (not isinstance(assets, list) or len(assets) != len(sizes)
            or any(a["state"] != "uploaded" or type(a["size"]) is not int for a in assets)
            or {a["name"]: a["size"] for a in assets} != sizes):
        raise RuntimeError("远端附件的名称、长度或上传状态不符")


def publish(tag: str, commit: str, output: Path) -> str:
    notes, sizes = _delivery(tag, output)
    title = f"食运降临 {tag}"
    url = f"https://github.com/{REPO}/releases/tag/{tag}"
    preflight(tag, commit)
    try:
        created = _gh("release", "create", tag, "--repo", "github.com/" + REPO, "--verify-tag",
                      "--title", title, "--notes-file", "notes.md", *sizes, cwd=output)
        if created.strip() != url:
            raise RuntimeError("创建结果与预期发布地址不符")
        _check_tag(tag, commit)
        _verify(tag, title, url, notes, sizes)
    except (OSError, subprocess.CalledProcessError, KeyError, TypeError, ValueError, RuntimeError) as error:
        raise RuntimeError(f"{tag} 发布结果未确认：{error}。请人工核对正式版和草稿，不要直接重试") from error
    return url
