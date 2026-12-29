"""历史样片编目，所有时间均为各自视频中的秒数。"""
from dataclasses import dataclass, replace
from pathlib import Path
import re


# 仅给出允许递归的目录。不要把 originals、工作副本或样片室自己的副本当成新片。
_BOARDS = {"board-12": "storyboard-v12", "board-12_5": "storyboard-v12.5"}
_ANDROID = {"android-13": "0.1", "android-14": "0.2"}
_STAGES = {"delivery", "animatic", "qa", "evidence"}
_EXCLUDED = {
    "originals", "research", "references", "reference", "refs", "ref", "参考", "调研",
    "src", "source", "sources", "worktree", "worktrees", "源码",
    "build", "dist", "generated", "cache", "temp", "tmp", "临时", "缓存",
    "media", "trash", "回收站",
}
_TEMP_FILE = re.compile(r"(?:^|[._-])(?:(?:tmp|temp)(?:[._-]|$)|(?:part|partial|crdownload|download)(?:\.|$))", re.I)


def skip_directory(name: str) -> bool:
    """递归前按单层目录名剪枝，也排除 source-build 等复合目录。"""
    name = name.casefold()
    return (name.startswith((".", "~", "$")) or name in {"screening-room", "__pycache__", "node_modules"}
            or any(part in _EXCLUDED for part in re.split(r"[-_. ]+", name)))


def clip_key(alias: str, relative: str) -> str | None:
    """将版本根下的相对路径还原为稳定的索引键，供 UUID、收藏和旧链接共用。"""
    *folders, filename = relative.split("/")
    if (not filename or filename.startswith((".", "~")) or _TEMP_FILE.search(filename)
            or any(not folder or skip_directory(folder) for folder in folders)):
        return None
    if not alias.startswith("v"):
        return f"{alias}/{relative}"
    if folders and folders[0].lower() in _STAGES:
        stage, rest = relative.split("/", 1)
        return f"{alias}-{stage.lower()}/{rest}"
    # 新入口独占一个后缀，避免 v15-animatic/ 与 v15/animatic/ 下的同名文件撞键。
    return f"{alias}-clips/{relative}"


def _directory(path: Path) -> bool:
    return not path.is_symlink() and not path.is_junction() and path.is_dir()


def sources(art: Path, research: Path, temp: Path) -> list[tuple[str, Path]]:
    roots = []
    if _directory(art):
        for folder in sorted(art.iterdir()):
            name = folder.name.lower()
            if not re.fullmatch(r"v[0-9]+(?:\.[0-9]+)?(?:-[a-z0-9_-]+)?", name):
                continue
            if not skip_directory(name):
                roots.append((name.replace(".", "_"), folder))
        production = art / "production"
        if _directory(production):
            for name in _ANDROID:
                if _directory(production / name):
                    roots.append((name, production / name / "delivery"))
    if _directory(research):
        roots.extend((alias, research / name) for alias, name in _BOARDS.items())
    if _directory(temp):
        for name in (*_ANDROID, "v13-locked"):
            if _directory(temp / name):
                roots.append((f"qa-{name}", temp / name / "qa"))
    return [(alias, root) for alias, root in roots if _directory(root)]


@dataclass(frozen=True)
class _Cut:
    title: str
    kind: str
    poster: float
    note: str
    anchor: float | None = None
    # 跳转秒、章节名、取景秒、横条裁切的 object-position Y 百分比。
    chapters: tuple[tuple[float, str, float, int], ...] = ()
    poster_y: int | None = None
    # 同版本主片按偏移量降序排列，不依赖文件修改时间。
    order_offset: int = 0


# V13、V14 的交付说明和取证记录给出录屏原点；两片均在演出 F240 触梁。
# 0.2、V12.5 从菜单开始录制，按亮核落到提梁的首个闪光画面分别取帧。
_V14 = .90933 + 240 / 60
_V13 = 1.065 + 240 / 60
_RIVER = 851 / 60
_HALF = 849 / 60
_ANIMATIC_HIT = 231 / 60
_ANIMATIC_CHAPTERS = (
    (0, "起势", .9, 28), (2, "湖心", 2.6, 79), (2.9, "俯冲", 196 / 60, 63),
    (_ANIMATIC_HIT, "触梁", 224 / 60, 59), (4.55, "贴镜", 4.55, 48), (472 / 60, "偷看", 502 / 60, 100),
)


def _star_study(title: str) -> _Cut:
    # 只截原片 F492–611。起势看盘中的蛋，星现和题字改看上方留白。
    return _Cut(
        f"星仪 · {title}", "试样", 96 / 60,
        "两秒看五星亮起、「茶叶蛋」三字落定。配乐取自《第一筷，给你》晨光版。",
        chapters=((0, "起势", 12 / 60, 47), (.3, "星现", 50 / 60, 6), (.9, "题字", 96 / 60, 14)),
        poster_y=5)


# 天外一筷三版各有节拍，只在触梁与撞镜会合。时间点按 60 fps 成片计。
_HAND_HIT = 270 / 60
_FOR_YOU = _Cut(
    "第一筷，给你 · 原声版", "分镜", 56 / 60, "一双漆筷从晨云里降下来，绕过茶叶蛋，轻轻把盘子推到你面前。",
    _HAND_HIT, ((0, "执筷", 54 / 60, 28), (140 / 60, "湖心", 171 / 60, 78),
                (_HAND_HIT, "触梁", 264 / 60, 57), (334 / 60, "撞镜", 326 / 60, 49),
                (464 / 60, "推盘", 522 / 60, 59), (589 / 60, "偷看", 636 / 60, 100)), poster_y=25)
# 推盘仍从 F464 看起，取景换到「茶叶蛋」三字落定、笼盖探头之前。
_SEAL = replace(
    _FOR_YOU, title="朱砂拓印 · 晨光版", poster=588 / 60, poster_y=5, order_offset=1,
    note="漆筷把茶叶蛋推到面前。一笔朱砂掠过，五颗星依次落印，写下菜名。",
    chapters=tuple((t, label, 588 / 60, 6) if label == "推盘" else (t, label, still, y)
                   for t, label, still, y in _FOR_YOU.chapters))
_MAIN = {
    "v31-animatic/V31-三餐开席·家庭版模拟器实录.mp4": _Cut(
        "三餐开席 · 家庭版", "实录", 9., "模拟器实录，依次体验三餐。",
        chapters=((4., "早餐", 10., 55), (26., "午餐", 30., 55), (45., "晚餐", 50., 55))),
    "v19_2-animatic/V19.2-出笼跟镜.mp4": _Cut(
        "出笼跟镜 · 三维食签墙", "实录", 12.0418,
        "首盘先坐在篦面，随笼口推近，从蒸汽里显出再端起。与 V19.1 使用相同搭配、换菜和《云上来客》原声。",
        3.9885 + 270/60, ((0, "搭配", 3.5685, 78), (3.9885, "开席", 7.4285, 75),
                           (10.9818, "出笼", 12.1618, 53), (18.2185, "换一道", 20.2585, 32),
                           (21.2971, "整餐重抽", 24.4471, 41), (30.3941, "食单", 31.6441, 47)),
        poster_y=53),
    "v19_1-animatic/V19.1-端上桌.mp4": _Cut(
        "端上桌 · 三维食签墙", "实录", 17.8283,
        "与 V19 同一餐：两份主食、一份点心、一杯饮品。留意馄饨碗的俯角，换一道时鲜肉包先撤走，糯米烧卖再落在原位。配乐《云上来客》。",
        3.9873 + 270/60, ((0, "搭配", 3.5673, 78), (3.9873, "开席", 7.4273, 75),
                           (11.2106, "入格", 12.1606, 53), (18.1983, "换一道", 20.2383, 32),
                           (21.2896, "整餐重抽", 24.4396, 41), (30.3766, "食单", 31.6266, 47)),
        poster_y=38),
    "v19-animatic/V19-开席入格.mp4": _Cut(
        "一笼开席 · 食签墙", "实录", 16.98,
        "从日常搭配加一份主食，连开四格。点左上格把鲜肉包换成糯米烧卖，再整餐重抽。配乐与音效沿用《云上来客》。",
        4.0953 + 270/60, ((0, "搭配", 3.72, 78), (4.0953, "开席", 7.5, 76),
                           (11.4753, "入格", 12.15, 54), (17.72, "换一道", 18.93, 31),
                           (19.68, "整餐重抽", 22.67, 38), (28.49, "食单", 29.9, 53)), poster_y=38),
    # 保留已有单片键，以免换轨改变链接、收藏和备注归属。
    **{f"v18_3-animatic/V18.3-晨光-{dish}.mp4": replace(
        _SEAL, title=f"云上来客 · {dish}", order_offset=2-i, poster_y=58,
        note=f"{dish}与其他早餐共用早市晴光场景和《云上来客》完整音轨。第 443 帧开始揭晓，筷子只推盘。")
       for i, dish in enumerate(("茶叶蛋", "鲜肉包", "水蒸蛋"))},
    "v18_2-animatic/V18.2-morning.mp4": replace(
        _SEAL, title="早市晴光 · 晨光版",
        note="出云时，湖心岛仍是初照的竹色。片尾街巷的晨光更通透了，五颗星落进一笔朱砂。"),
    "v18_2-animatic/V18.2-skyguest.mp4": replace(
        _SEAL, title="早市晴光 · 云上来客", order_offset=0,
        note="出云时的湖心岛保留原来的光色，片尾街巷换上通透的朝阳。点「对比放映」，听两首曲子如何衬托朱砂落印。"),
    "v18_1-animatic/V18.1-morning.mp4": replace(
        _SEAL, title="初照湖心 · 晨光版",
        note="晨光照上湖心岛。看镜头出云时的竹色，听触梁的脆响，再看五颗星落进朱砂里。"),
    "v18_1-animatic/V18.1-skyguest.mp4": replace(
        _SEAL, title="初照湖心 · 云上来客", order_offset=0,
        note="从湖心岛到朱砂落印，画面不变。留意出云时的竹色，点「对比放映」听两首曲子如何衬托触梁那一拍。"),
    "v18-animatic/V18-morning.mp4": _SEAL,
    "v18-animatic/V18-skyguest.mp4": replace(
        _SEAL, title="朱砂拓印 · 云上来客", order_offset=0,
        note="同一盘茶叶蛋，换一首《云上来客》。点「对比放映」，听两版配乐如何衬托朱砂落印。"),
    "v17_1-animatic/V17.1-stars.mp4": _star_study("金错云衡"),
    "v17_2-animatic/V17.2-stars.mp4": _star_study("点翠映月"),
    "v17_3-animatic/V17.3-stars.mp4": _star_study("朱砂拓印"),
    "v17_4-animatic/V17.4-stars.mp4": _star_study("凝露星窗"),
    "v16_1-animatic/V16.1-skyguest.mp4": replace(
        _FOR_YOU, title="第一筷，给你 · 云上来客", order_offset=2,
        note="同一份早餐，换一首为这 11.4 秒写的曲子。听筷子穿云、竹盖滑落和递到面前的那一刻。"),
    "v16_1-animatic/V16.1-morning.mp4": replace(
        _FOR_YOU, title="第一筷，给你 · 晨光版", order_offset=1,
        note="同画不同声。乐声从执筷一路延续到推盘，听竹盖撞上玻璃，再慢慢滑下来。"),
    "v16_1-animatic/V16.1-for-you.mp4": _FOR_YOU,
    "v16_2-animatic/V16.2-caught.mp4": _Cut(
        "神筷偷嘴", "分镜", 689 / 60, "鲜肉包冒着热气，笼盖后却多了两根筷尖。看谁能抢到第一口。",
        _HAND_HIT, ((0, "执筷", 41 / 60, 28), (131 / 60, "湖心", 160 / 60, 78),
                    (270 / 60, "触梁", 263 / 60, 57), (334 / 60, "撞镜", 327 / 60, 49),
                    (438 / 60, "鲜肉包", 529 / 60, 58), (587 / 60, "偷嘴", 682 / 60, 90)), poster_y=81),
    "v16_3-animatic/V16.3-one-ring.mp4": _Cut(
        "千钧一葱", "分镜", 566 / 60, "只为给水蒸蛋点上一圈葱花，厨神连过云海都没敢松手。",
        _HAND_HIT, ((0, "执筷", 54 / 60, 28), (150 / 60, "湖心", 179 / 60, 78),
                    (270 / 60, "触梁", 265 / 60, 57), (334 / 60, "撞镜", 325 / 60, 49),
                    (467 / 60, "落葱", 537 / 60, 57), (624 / 60, "偷看", 681 / 60, 100)), poster_y=54),
    "v16-animatic/V16-no-caption.mp4": _Cut(
        "去批注试样", "试样", 502 / 60,
        "仍以流星开场。片尾去掉批注和朱印，五星落定后，笼盖照旧探头偷看茶叶蛋。巨手执筷的三种故事从 V16.1 开始。",
        _ANIMATIC_HIT, _ANIMATIC_CHAPTERS, poster_y=55),
    "v15-animatic/V15-animatic.mp4": _Cut(
        "偷看一眼", "正片", 192 / 60, "笼盖滑出画面，等五星落定，又从右下角探了回来。",
        _ANIMATIC_HIT, _ANIMATIC_CHAPTERS, poster_y=81),
    "v14-delivery/V14-simulator.mp4": _Cut(
        "一笼山河", "实录", 8.7, "金光从笼缝升空，镜头落回盘前，茶叶蛋轻轻弹了两下。",
        _V14, ((.91, "起势", 1.8, 51), (2.81, "湖心", 3.3, 78),
               (3.81, "追星", 4.33, 48), (_V14, "触梁", 4.81, 45),
               (5.71, "贴镜", 5.8, 48), (7.61, "落盘", 7.7, 55)),
        poster_y=54),
    "v13-delivery/V13-simulator.mp4": _Cut(
        "湖心留拍 · 实时版", "实录", 4.18, "按母版机位实时重拍，留意镜头怎样追过下坠的流星。",
        _V13, ((1.07, "云海", 1.2, 14), (2.97, "湖心", 3.2, 78),
               (3.97, "俯冲", 4.3, 55), (_V13, "触梁", 4.95, 45),
               (5.87, "撞镜", 5.95, 48), (7.77, "落碟", 7.85, 57)),
        poster_y=87),
    "board-12_5/Shiyun-v12.5.mp4": _Cut(
        "一路下坠", "实录", 13.35, "从三餐街景回到早餐，俯冲时星核不再向画面上方回弹。",
        _HALF, ((0, "沿街", 5.3, 52), (10.2, "云海", 10.2, 44),
                (12.1, "湖心", 12.6, 76), (_HALF, "触梁", 14.06, 46),
                (15, "贴镜", 15, 48), (16.9, "落碟", 16.9, 54)),
        poster_y=68),
    "board-12/breakfast-plunge.mp4": _Cut(
        "湖心留拍", "正片", 2.25, "预渲染母版把湖心留了整整一秒，随后才追星俯冲。",
        4, ((0, "云海", .5, 30), (1.9, "湖心", 2.25, 77),
            (2.9, "追星", 3.4, 48), (4, "触梁", 3.9, 46),
            (4.8, "撞镜", 4.85, 48), (6.7, "落碟", 6.9, 57)),
        poster_y=78),
    "android-14/Shiyun-river.mp4": _Cut(
        "沿河入席", "实录", 10.2, "首次把整段演出搬到安卓，沿街换景后能看到笼盖贴镜挣扎。",
        _RIVER, ((0, "沿街", 5.3, 52), (10.2, "云海", 10.2, 44),
                 (12.1, "湖心", 12.6, 76), (_RIVER, "触梁", 14.06, 46),
                 (15, "贴镜", 15, 48), (16.9, "落碟", 16.9, 54)),
        poster_y=44),
    "android-13/Shiyun-walkthrough.mp4": _Cut(
        "三餐初见", "实录", 1.6, "俯冲只用两秒多，撞击闪光后直接揭晓，没有甩盖和贴镜。",
        chapters=((0, "早餐", .4, 49), (1.6, "午餐", 1.6, 49), (3.3, "晚餐", 3.3, 49),
                  (6.6, "俯冲", 7.65, 61), (9.7, "揭晓", 9.7, 49), (11.4, "再抽", 11.4, 44)),
        poster_y=49),
}

_EXTRAS = {
    "v19_2-animatic/V19.2-出笼对照.mp4": _Cut(
        "首盘跟镜 · V19.1 与 V19.2", "对照", 1.56,
        "左 V19.1，右 V19.2。揭盖后先看鲜肉包，再四分之一速回放推近和端盘，最后看整餐重抽的三明治。",
        chapters=((0, "出笼原速", 1.58, 54), (3.8, "跟镜慢放", 6.1, 53),
                  (9.8, "整餐重抽", 10.72, 54)), poster_y=53, order_offset=-1),
    "v19_1-animatic/V19.1-端盘对照.mp4": _Cut(
        "端盘对照 · V19 与 V19.1", "对照", 5.96,
        "左 V19，右 V19.1。按揭晓、鲜肉包换糯米烧卖、整餐重抽各自同步。听右侧原速声轨，末段放大左上餐位，静音半速看撤盘与落桌。",
        chapters=((0, "连抽入格", 1.21, 56), (6.6, "换一道", 7.94, 34),
                  (9.2, "整餐重抽", 12.13, 39), (16, "半速看换菜", 18.78, 54)),
        poster_y=41, order_offset=-1),
    "v18_3-animatic/V18.3-三菜同屏.mp4": replace(
        _SEAL, title="云上来客 · 三菜同屏", kind="对照", poster_y=55, order_offset=-1,
        note="左起是茶叶蛋、鲜肉包、水蒸蛋。点「揭晓」看差异出现的第一帧，三栏共用一条《云上来客》原声。",
        chapters=tuple((443/60, "揭晓", 576/60, 58) if c[1] == "推盘" else c for c in _SEAL.chapters)),
    "v16-animatic/V16-triptych.mp4": _Cut(
        "天外一筷 · 三版同屏", "对照", 46 / 60,
        "从左至右是 V16.1、V16.2、V16.3。触梁、撞镜同拍；声音取中间《神筷偷嘴》。",
        _HAND_HIT, ((0, "执筷", .8, 32), (2.5, "湖心", 2.86, 70),
                    (_HAND_HIT, "触梁", 4.4, 55), (334 / 60, "撞镜", 5.41, 53),
                    (7.7, "揭晓", 9.1, 60), (9.78, "偷看", 11.28, 84))),
    "v15-animatic/V15-half-speed.mp4": _Cut(
        "偷看一眼 · 半速", "慢放", 4.68, "全片半速播放，细看笼盖两次回抓的幅度。", 231 / 30),
    "v14-delivery/V13-vs-V14.mp4": _Cut(
        "两种落盘", "对照", 7.51, "左侧 V13 精致档，右侧 V14 均衡档，留意盘前机位的变化。", .775 + 4),
    "v14-delivery/V14-menu.mp4": _Cut(
        "十八字食签", "实录", 11.01, "短屏上用朱漆食签揭晓，核对中英文混排的长菜名。", .88 + 4),
    "v14-delivery/evidence/b-compact.webm": _Cut(
        "短屏原录", "实录", 8.37, "长菜名的精致档原录，保留录屏器加上的上下黑边。"),
    "v14-delivery/evidence/b-continuous.webm": _Cut(
        "再抽与跳过", "实录", 17.18, "精致档连续录下首轮、结果停留和再抽跳过。"),
    "v14-delivery/evidence/d-balanced.webm": _Cut(
        "均衡档原录", "实录", 1.24, "早餐主片的画面来源，保留模拟器的音量与录制时钟。", _V14),
    "v13-delivery/V13-vs-V12.mp4": _Cut(
        "母版与实时", "对照", 4.21, "左侧 V12 原片，右侧 V13 模拟器，两栏在同一拍换机位。", 4),
    "v13-delivery/V13-detail-half.mp4": _Cut(
        "俯冲到落碟", "慢放", 4.91, "截取母版与实时版第 94 至 420 帧，每格放两次。", (240 - 94) / 30),
    "v13-delivery/evidence/studio-c.webm": _Cut(
        "精致档原录", "实录", 5.37, "保留早餐首页与揭晓按钮的模拟器内录，是同屏片的右栏来源。", _V13),
    "v13-qa/a-pair.mp4": _Cut(
        "双栏初剪", "对照", 2.43, "第一轮同屏合成，左右并看湖心留拍。"),
    "qa-v13-locked/b-pair.mp4": _Cut(
        "双栏复剪", "对照", 6.08, "第二轮同屏合成，留意笼盖滑落时右栏下部的亮度。"),
    "qa-v13-locked/c-pair.mp4": _Cut(
        "双栏定稿", "对照", 4.21, "定稿审片，可与第二轮相同尺寸的滑落画面对看。"),
    "board-12_5/V12-vs-realtime.mp4": _Cut(
        "三次俯冲", "对照", 2.03, "从左至右是 V12、首次移植和 V12.5，原速之后接半速。"),
    "board-12/plunge-comparison.mp4": _Cut(
        "V11 与 V12 · 湖心", "对照", 1.1, "左栏仅存 V11 第 96 至 251 帧，右栏为 V12，先原速再半速。", (240 - 96) / 60),
}

# 试拍不沿用交付片时钟。预览点取自各自录屏，避开冷启动、黑场与系统桌面。
_TAKES = {
    "qa-android-13/dawn-take.mp4": ("晨光试拍", .92, "看清晨街景怎样切进湖面。"),
    "qa-android-13/stage-take.mp4": ("舞台切入", .58, "记录早餐页与结果之间的黑场。"),
    "qa-android-13/three-take.mp4": ("三秒俯冲", 2.27, "从竹笼首页一路拍到金光落下。"),
    "qa-android-13/walkthrough.mp4": ("三餐走查", 3.97, "保留早期换餐、抽取与回到首页的操作过程。"),
    "qa-android-14/ceremony-a.mp4": ("开笼初拍", 1.31, "第一轮开笼试拍，从云海看向湖面。"),
    "qa-android-14/ceremony-b.mp4": ("开笼复拍", 8.51, "第二轮开笼试拍，落盘后停在结果页。"),
    "qa-android-14/cold-fence.mp4": ("冷启过渡", 2.72, "竹笼出现前，标题下方先亮出星形标记。"),
    "qa-android-14/cold-fixed.mp4": ("冷启复拍", 2.71, "在短屏上重拍从黑底题字到竹笼出场的过渡。"),
    "qa-android-14/cold-ui.mp4": ("冷启界面", 3.9, "观察短屏上标题、竹笼和抽取按钮出现的顺序。"),
    "qa-android-14/dive-c-cut.mp4": ("俯冲 C · 截段", 1.24, "只看 C 轮从出云到落向提梁的片段。"),
    "qa-android-14/dive-c.webm": ("俯冲 C · 原录", 5.4, "C 轮保留俯冲之后甩盖和揭晓的画面。"),
    "qa-android-14/dive-d-cut.mp4": ("俯冲 D · 截段", 1.79, "D 轮短切，可与 C 轮并看星核经过笼盖的轨迹。"),
    "qa-android-14/dive-d.webm": ("俯冲 D · 原录", 8.5, "D 轮从高空到落盘，另有单独的俯冲截段。"),
    "qa-android-14/full-live.mp4": ("整场试演", 3.4, "从云海追到揭晓，录下竹盖贴满画面的瞬间。"),
    "qa-android-14/market-a.mp4": ("沿街试拍 A", 1.1, "从暖灯下的砂锅出发，沿街滑回早餐摊。"),
    "qa-android-14/market-b.mp4": ("沿街试拍 B", 2.86, "看午餐面碗怎样从柱子后露出来。"),
    "qa-android-14/market-c.mp4": ("沿街试拍 C", 4.97, "第三轮横滑，留意早餐摊两侧的遮挡。"),
    "qa-android-14/market-host.webm": ("沿街短录", 3.24, "约五秒，从晚餐砂锅经过面摊到早餐竹笼。"),
    "qa-android-14/market-surface.mp4": ("沿街往返", 7.18, "从晚餐滑到早餐再返回，观察灯笼经过画面边缘。"),
    "qa-android-14/release-play.webm": ("从启动到揭晓", 6.66, "从应用启动图标开始，保留整段演出过程。"),
    "qa-android-14/river-early-mux.mp4": ("沿河初混", 13.87, "沿河演出的早期合片，可与定稿核对声画落点。"),
    "qa-android-14/river-final.mp4": ("沿河定稿", 18.56, "试录目录里的合片定稿，片尾停在五星菜名。"),
    "qa-android-14/river-live.webm": ("沿河原录", 5.55, "三餐沿街切换后再抽早餐，保留原始录屏时钟。"),
    "qa-android-14/story-exact.webm": ("全段留样", 5.56, "从高空拍到茶叶蛋落盘，能看到竹盖翻起的背面。"),
    "qa-android-14/vhalf-live.webm": ("下坠原录", 13.93, "V12.5 的模拟器原录，带整段三餐往返操作。"),
}


def _version(key: str) -> str:
    root = key.partition("/")[0]
    if key == "qa-android-14/vhalf-live.webm":
        return "V12.5"
    name = root.removeprefix("qa-")
    if name in _ANDROID:
        return _ANDROID[name]
    number = name.removeprefix("board-").removeprefix("v").partition("-")[0]
    return "V" + number.replace("_", ".")


# 文件仍用制片时的路径作稳定键；展示版号按三餐各自发行，不改链接和收藏。
_FINAL = {
    "v22_3-animatic/V22.3-一匙载舟·过桥听水（实录拟音版）.mp4": ("午餐", _Cut("一匙载舟", "正片", 2.1, "青花水乡收进瓷匙，漆盘回到桌上。",
        chapters=((0., "入画", .65, 55), (2., "行舟", 2.5, 53), (4.3, "回匙", 4.55, 55), (6.85, "落盘", 7.25, 57)))),
    "v26_7-animatic/V26.7-早雀打滑·晨窗听雀（实录拟音版）.mp4": ("早餐", _Cut("早雀打滑", "正片", 1.4, "花窗吹开，早雀随白纱探入屋里。",
        chapters=((0., "早雀", .65, 54), (3., "打滑", 3.9, 61), (5.3, "开窗", 5.45, 44), (6., "掀帘", 6.3, 76), (7.45, "入席", 8.35, 57)))),
    "v30_4-animatic/V30.4-折夜成席·月归灯下（弦乐连奏版）.mp4": ("晚餐", _Cut("折夜成席", "正片", 4.6, "月印碎开，折纸里的月光落到碗底。",
        chapters=((0., "入夜", 1., 50), (3., "折纸", 3.25, 53), (5.4, "月印", 5.55, 50), (6.5, "开匣", 6.65, 53), (7.5, "入席", 8.15, 53)))),
}


def describe(key: str, duration: float) -> dict:
    version = _version(key)
    series, cut = _FINAL.get(key, (None, _MAIN.get(key) or _EXTRAS.get(key)))
    if not cut:
        title, poster, note = _TAKES.get(key, (
            Path(key).stem, duration / 3, "按所在目录归档，尚未标记分镜与触梁时间。"))
        cut = _Cut(title, "试拍", poster, note)
    return {
        "version": "1.0" if series else version,
        **({"series": series} if series else {}),
        "title": cut.title,
        "kind": cut.kind,
        "primary": bool(series) or key in _MAIN,
        "order": round(float(version.removeprefix("V")) * 1000) + cut.order_offset,
        "poster": cut.poster if cut.poster < duration else duration / 3,
        **({"posterY": cut.poster_y} if cut.poster_y is not None else {}),
        "chapters": [
            {"t": t, "label": label, "still": still if still < duration else t, "y": y}
            for t, label, still, y in cut.chapters if t < duration
        ],
        "anchor": cut.anchor if cut.anchor is not None and cut.anchor < duration else None,
        "note": cut.note,
    }
