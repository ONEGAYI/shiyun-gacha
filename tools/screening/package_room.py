"""把本地放映器打成单个 Python 包；不打包用户视频、索引、缩略图或缓存。"""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE=Path(__file__).resolve().parent
PROGRAM="Shiyun-Screening.pyz"
MODULES=("vault.py","history.py","room_server.py")
ASSETS=("index.html","app.js","ui.js","files.js","player.js","app.css","player.css","brand.svg")


def publish(dest):
    dest=Path(dest)
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest) as scratch:
        stage=Path(scratch)
        with ZipFile(stage/PROGRAM,"x",compression=ZIP_DEFLATED) as z:
            z.writestr("__main__.py","from room_server import main\nmain()\n")
            for f in MODULES:
                z.write(SOURCE/f, f)
            for f in ASSETS:
                z.write(SOURCE/"static"/f, "static/"+f)
        for verb,params in [("打开","--background --open"),("关闭","--stop")]:
            script=stage/(verb+"样片室.cmd")
            script.write_text('@echo off\nsetlocal\ncd /d "%~dp0"\n'
                              'python -B "%~dp0'+PROGRAM+'" '+params+'\n'
                              'if errorlevel 1 pause\n',encoding="ascii",newline="\r\n")
        for p in stage.iterdir():
            p.replace(dest/p.name)
    return dest/PROGRAM


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="放置样片室的目录（同名应用与启动命令将更新）")
    print(publish(parser.parse_args().folder))
