"""把本地放映器打成单个 Python 包；不打包用户视频、索引、样片缩略图或缓存。"""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

from menu_catalog import menu_assets
from room_server import STATIC

SOURCE=Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent / "pack"))
from handoff import publish_files

PROGRAM="Shiyun-Screening.pyz"
MODULES=("vault.py","history.py","room_server.py")


def publish(dest, menu_pack=None):
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest) as scratch:
        stage=Path(scratch)
        with ZipFile(stage/PROGRAM,"x",compression=ZIP_DEFLATED) as z:
            z.writestr("__main__.py","from room_server import main\nmain()\n")
            for f in MODULES:
                z.write(SOURCE/f, f)
            for f in sorted(STATIC):
                z.write(SOURCE/"static"/f, "static/"+f)
            for name, data in menu_assets(menu_pack, strict=True).items():
                z.writestr("static/"+name, data)
        for verb,params in [("打开","--background --open"),("关闭","--stop")]:
            script=stage/(verb+"样片室.cmd")
            script.write_text('@echo off\nsetlocal\ncd /d "%~dp0"\n'
                              'python -B "%~dp0'+PROGRAM+'" '+params+'\n'
                              'if errorlevel 1 pause\n',encoding="ascii",newline="\r\n")
        publish_files({dest / p.name: p for p in stage.iterdir()})
    return dest/PROGRAM


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="放置样片室的目录（同名应用与启动命令将更新）")
    parser.add_argument("--menu-pack",type=Path,metavar="PATH",
                        help="官方包目录、base.sypack（自动读取同目录主题包）或含全部小图的旧单包；省略则只带锁定目录中的文字菜单")
    args = parser.parse_args()
    try:
        print(publish(args.folder, args.menu_pack))
    except (BadZipFile, KeyError, OSError, ValueError) as error:
        parser.error(f"样片室打包失败：{error}")
