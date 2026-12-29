"""分发件必须只含程序与官方菜单并能脱离 Git 目录启动，关闭时不影响其他进程。"""
import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from zipfile import ZipFile

from package_room import publish


class PublishedRoom(unittest.TestCase):
    def test_isolated_launch_reopen_and_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            dest=root/"屏幕 01"
            archive=publish(dest)
            self.assertEqual({p.name for p in dest.iterdir()},
                             {"打开样片室.cmd","关闭样片室.cmd","Shiyun-Screening.pyz"})
            with ZipFile(archive) as src:
                self.assertIn("static/player.js",src.namelist())
                self.assertNotIn("test_server.py",src.namelist())
                self.assertEqual([n for n in src.namelist() if n.endswith("json")], ["static/menu.json"])
                self.assertFalse(any(n.endswith(("mp4","webm","jpg","log","apk","webp","tray","sypack")) for n in src.namelist()))
            with socket.socket() as s:
                s.bind(("127.0.0.1",0))
                port=s.getsockname()[1]
            def run(*arg):
                subprocess.run([sys.executable,"-B",str(archive),"--port",str(port),
                                "--art",str(root/"库"),"--temp",str(root/"缓存"),
                                "--research",str(root/"历史"),*arg],cwd=root,check=True,timeout=30)
            def get(path):
                c=http.client.HTTPConnection("127.0.0.1",port,timeout=4)
                try:
                    c.request("GET",path)
                    r=c.getresponse()
                    self.assertEqual(r.status,200)
                    return r.read()
                finally:
                    c.close()
            try:
                run("--background")
                for asset in ("/","/app.js","/ui.js","/player.js","/files.js","/app.css","/player.css","/brand.svg"):
                    self.assertGreater(len(get(asset)),70)
                before=json.loads(get("/api/library"))
                self.assertEqual(before["items"],[])
                run("--background")
                self.assertEqual(before,json.loads(get("/api/library")))
            finally:
                run("--stop")
            with self.assertRaises(OSError):
                get("/api/health")


if __name__=="__main__":
    unittest.main()
