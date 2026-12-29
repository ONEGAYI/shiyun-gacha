"""食运降临样片室。本机 HTTP 区间放映、审片数据与受限的文件操作。"""
import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, unquote, quote, urlsplit
import webbrowser
from zipfile import ZipFile, is_zipfile

from vault import file_revision


APP = "shiyun-screening-room/1"
HOST, PORT = "127.0.0.1", 47652
STATIC = {"index.html","app.css","app.js","brand.svg","player.js","player.css","ui.js","files.js","menu.js","menu.css"}
TYPES = {".html":"text/html; charset=utf-8", ".css":"text/css; charset=utf-8",
         ".js":"text/javascript; charset=utf-8", ".svg":"image/svg+xml",
         ".webp":"image/webp", ".json":"application/json; charset=utf-8",
         ".mov":"video/quicktime", ".mp4":"video/mp4", ".webm":"video/webm", ".m4v":"video/mp4"}
MAX_IMPORT = 2048 * 1024 * 1024
HIDDEN = getattr(subprocess,"CREATE_NO_WINDOW",0)


def assets():
    """既能从源码运行，也能用 zipapp 发布。客户端永远不能请求任意磁盘路径。"""
    launcher = Path(sys.argv[0])
    if launcher.suffix == ".pyz" and is_zipfile(launcher):
        with ZipFile(launcher) as z:
            names = [p.removeprefix("static/") for p in z.namelist() if p.startswith("static/")]
            return {n:z.read("static/"+n) for n in names
                    if n in STATIC or n == "menu.json" or re.fullmatch(r"food/[a-z0-9_-]+\.webp", n)}
    from menu_catalog import menu_assets
    folder = Path(__file__).resolve().parent/"static"
    pack = folder.parents[2]/"app/build/packs/base.sypack"
    base = {n:(folder/n).read_bytes() for n in STATIC if (folder/n).is_file()}
    return base | menu_assets(pack if pack.is_file() else None)


def interval(value, length):
    if not value:
        return 0,length
    m = re.fullmatch(r"bytes=(\d{0,19})-(\d{0,19})",value.strip())
    if not m or not any(m.groups()):
        raise ValueError
    a,b = m.groups()
    start = int(a) if a else max(0,length-int(b))
    end = min(length,int(b)+1) if a and b else length
    if not 0 <= start < end <= length:
        raise ValueError
    return start,end


class ClipChanged(Exception):
    """请求已指向被替换的版本，不可拼接其他文件的字节。"""


def check_file(row, stat):
    if file_revision(stat)!=row["revision"]:
        raise ClipChanged


class Room(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, address, vault, cache):
        self.vault = vault
        self.cache = Path(cache)
        self.static = assets()
        self.token = secrets.token_urlsafe(24)
        self.mutex = threading.RLock()
        self.closing = False
        self.encode = threading.BoundedSemaphore(3)
        self.pending = {}
        self.by_id = {}
        self.revision = secrets.token_urlsafe(12)
        self.next_check = 0.0
        super().__init__(address,Handler)
        self.host = "%s:%s" % self.server_address

    def changed(self):
        # 每次启动和更改都有新游标，旧页面重连时会取得当前会话令牌。
        self.revision = secrets.token_urlsafe(12)
        self.by_id.clear()

    def catalog(self,refresh=False,since=None):
        with self.mutex:
            if refresh:
                items = self.vault.items(True)
                self.changed()
            else:
                # 可见页面触发检查。多个窗口合用同一次扫描；无人看片时不轮询磁盘。
                now = time.monotonic()
                if now >= self.next_check:
                    if self.vault.reconcile():
                        self.changed()
                    self.next_check = now + 1.0
                if since == self.revision:
                    return None
                items = self.vault.items()
            self.by_id = {row["id"]:row for row in items}
            return dict(items=items,token=self.token,revision=self.revision,warnings=list(self.vault.warnings))

    def record(self,key,version=None):
        # 调用者持有 mutex。保留无版本链接及旧站点用的 mtime 秒数。
        if key not in self.by_id:
            self.catalog()
        row=self.by_id[key]
        if version is not None and version!=row["revision"]:
            if not re.fullmatch(r"[0-9]{1,14}(?:[.][0-9]{1,10})?",version) or float(version)!=row["mtime"]:
                raise ClipChanged
        return row

    def source(self,key):
        try:
            return self.vault.path(key)
        except ValueError as exc:
            raise ClipChanged from exc

    def thumbnail(self,key,at,small,version):
        with self.mutex:
            row = self.record(key,version)
            if at=="poster":
                t = row["poster"]
            elif at.isdecimal() and len(at)<4 and int(at)<len(row["chapters"]):
                cue = row["chapters"][int(at)]
                t = cue.get("still",cue["t"])
            else:
                raise KeyError(at)
            path = self.source(key)
            stat = path.stat()
            check_file(row,stat)
            width = 300 if small else 720
            t = min(max(t,0.),max(0.,row["duration"]-.09))
            cache_key = (f"{key}-{stat.st_dev:x}-{stat.st_ino:x}-{stat.st_mtime_ns}-{stat.st_size}"
                         f"-{round(t*1000)}-{width}.jpg")
            target = self.cache/cache_key
            lock = self.pending.setdefault(cache_key,threading.Lock())
        # 同一海报只取一次。小尺寸图只为可见的条目生成，不复制视频。
        with lock:
            if target.is_file():
                return target.read_bytes()
            self.cache.mkdir(parents=True,exist_ok=True)
            with self.encode:
                command=[os.environ.get("FFMPEG","ffmpeg"),"-hide_banner","-loglevel","error",
                         "-nostdin","-threads","2","-protocol_whitelist","file","-ss",f"{t:.4f}",
                         "-f","mov" if path.suffix.lower()==".mp4" else "matroska","-i",str(path),"-map","0:v:0",
                         "-frames:v","1","-an","-filter_threads","1","-vf",f"scale={width}:-2:flags=lanczos",
                         "-threads","1","-q:v","3","-f","image2pipe","-vcodec","mjpeg","pipe:1"]
                result = subprocess.run(command,capture_output=True,timeout=22,creationflags=HIDDEN)
            check_file(row,path.stat())
            if result.returncode or not result.stdout.startswith(b"\xff\xd8"):
                raise ValueError("该位置无法取景，请刷新样片库")
            tmp=target.with_suffix(".tmp")
            tmp.write_bytes(result.stdout)
            tmp.replace(target)
            return result.stdout


class Handler(BaseHTTPRequestHandler):
    server_version = "ScreeningRoom"
    protocol_version = "HTTP/1.1"

    def log_message(self,*args):
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; script-src 'self'; "
                         "img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        super().end_headers()

    def respond(self,code,data,mime="application/json; charset=utf-8",cache="no-store"):
        if not isinstance(data,bytes):
            data=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control",cache)
        self.end_headers()
        if self.command!="HEAD":
            self.wfile.write(data)

    def reject(self,code,message):
        self.close_connection=True
        self.respond(code,{"error":message})

    def valid_request(self):
        if self.headers.get("Host")!=self.server.host:
            return False
        if self.command=="POST":
            return (self.headers.get("Origin")=="http://"+self.server.host
                    and self.headers.get("X-Room-Token")==self.server.token)
        # 用户从聊天或书签打开首页，不意味着第三方页面可以嵌入文件或读取清单。
        if (self.command=="GET" and self.path in ("/","/index.html")
                and self.headers.get("Sec-Fetch-Mode")=="navigate"
                and self.headers.get("Sec-Fetch-Dest")=="document"):
            return True
        return self.headers.get("Sec-Fetch-Site","none") in ("same-origin","none")

    def stream(self,key,download,version):
        with self.server.mutex:
            row=self.server.record(key,version)
            path=self.server.source(key)
            name=row["filename"]
            file=path.open("rb")
        with file:
            info=os.fstat(file.fileno())
            check_file(row,info)
            n=info.st_size
            raw=self.headers.get("Range")
            try:
                start,end=interval(raw,n)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range","bytes */%d"%n)
                self.send_header("Content-Length","0")
                self.end_headers()
                return
            self.send_response(206 if raw else 200)
            self.send_header("Accept-Ranges","bytes")
            self.send_header("Content-Type",TYPES.get(path.suffix.lower(),"application/octet-stream"))
            self.send_header("Content-Length",str(end-start))
            self.send_header("Cache-Control","private, no-cache")
            if raw:
                self.send_header("Content-Range","bytes %d-%d/%d"%(start,end-1,n))
            if download:
                self.send_header("Content-Disposition","attachment; filename*=UTF-8''"+quote(name))
            self.end_headers()
            if self.command=="HEAD":
                return
            file.seek(start)
            remaining=end-start
            while remaining:
                data=file.read(min(256*1024,remaining))
                if not data:
                    self.close_connection=True
                    return
                self.wfile.write(data)
                remaining-=len(data)

    def post(self,path):
        v=self.server.vault
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length",[]))!=1:
            return self.reject(411,"请提供文件长度")
        n=int(self.headers["Content-Length"])
        if n<0 or n>(MAX_IMPORT if path=="/api/import" else 8192):
            return self.reject(413,"单个文件不能超过 2 GiB")
        self.connection.settimeout(60)
        if path=="/api/stop":
            if n: return self.reject(400,"无需附加数据")
            with self.server.mutex:
                self.server.closing=True
            self.close_connection=True
            self.respond(200,dict(ok=True))
            self.server.shutdown()
            return
        if path=="/api/import":
            filename=unquote(self.headers.get("X-Filename",""),errors="strict")
            version=unquote(self.headers.get("X-Version",""),errors="strict")
            if not n:
                return self.reject(400,"请选择非空视频")
            with self.server.mutex:
                if self.server.closing: return self.reject(409,"样片室正在关闭")
                row=v.import_file(filename,version,self.rfile,n)
                self.server.changed()
            return self.respond(201,dict(item=row))
        if path=="/api/refresh":
            if n: self.rfile.read(n)
            return self.respond(200,self.server.catalog(True))
        if path not in ("/api/change","/api/reveal"):
            return self.reject(404,"此操作不存在")
        body=json.loads(self.rfile.read(n))
        if not isinstance(body,dict) or not isinstance(body.get("id"),str):
            return self.reject(400,"请选择样片")
        key=body["id"]
        if path=="/api/reveal":
            if os.name!="nt":
                return self.reject(400,"仅 Windows 支持在文件夹中定位")
            source=v.path(key)
            subprocess.Popen(["explorer.exe","/select,",str(source)])
            return self.respond(200,dict(ok=True))
        action,data=body.get("action"),body.get("data",{})
        if action not in ("update","copy","rename","trash","restore") or not isinstance(data,dict):
            return self.reject(400,"无效的操作")
        if (any(k not in ("title","version","favorite","filename") for k in data) or
            any(not isinstance(x,bool if k=="favorite" else str) for k,x in data.items())):
            return self.reject(400,"无效的样片信息")
        with self.server.mutex:
            if self.server.closing: return self.reject(409,"样片室正在关闭")
            expected=body.get("ifMatch")
            if expected is not None:
                current=self.server.record(key)
                fields=("revision","filename","title","version","trashed")
                if not isinstance(expected,dict) or any(expected.get(k)!=current[k] for k in fields):
                    return self.reject(409,"这部样片已被更新。请保留输入，重新打开管理窗口后再提交。")
            row=v.change(key,action,data)
            self.server.changed()
        self.respond(200,dict(item=row))

    def route(self):
        if not self.valid_request():
            return self.reject(403,"请在本机样片室操作，刷新页面后再试")
        url=urlsplit(self.path)
        p=url.path
        if self.command=="POST":
            return self.post(p)
        if p=="/api/health":
            return self.respond(200,dict(app=APP))
        if p=="/api/library":
            since=parse_qs(url.query,max_num_fields=4).get("since",[None])[0]
            doc=self.server.catalog(since=since)
            if doc is not None:
                return self.respond(200,doc)
            self.send_response(204)
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            return
        match=re.fullmatch(r"/api/(thumb|file)/([a-zA-Z0-9_-]{1,240})",p)
        if match:
            kind,key=match.groups()
            args=dict((k,v[0]) for k,v in parse_qs(url.query,max_num_fields=8).items())
            if kind=="file":
                return self.stream(key,args.get("download")=="1",args.get("v"))
            return self.respond(200,self.server.thumbnail(key,args.get("at","poster"),args.get("s")=="1",args.get("v")),
                                 "image/jpeg","private, max-age=3600")
        name=p[1:] or "index.html"
        if name in self.server.static:
            return self.respond(200,self.server.static[name],TYPES[Path(name).suffix],"no-cache")
        self.reject(404,"找不到这项内容")

    def do_GET(self):
        try:
            self.route()
        except (BrokenPipeError,ConnectionError,TimeoutError):
            self.close_connection=True
        except ClipChanged:
            self.reject(409,"样片正在更换，等待新版自动收录后再试。")
        except (KeyError,FileNotFoundError):
            self.reject(404,"样片或依赖文件已不在原处，请刷新后再试")
        except PermissionError:
            self.reject(409,"文件正在播放或无权修改，请停止播放后重试")
        except (ValueError,json.JSONDecodeError) as e:
            self.reject(400,str(e)[:150] or "请求格式有误")
        except Exception:
            logging.exception("Local screening request failed")
            self.reject(500,"操作未完成，请检查文件与运行日志")
    do_HEAD=do_GET
    do_POST=do_GET


def running(port):
    c=http.client.HTTPConnection(HOST,port,timeout=1)
    try:
        c.request("GET","/api/health")
        r=c.getresponse()
        return r.status==200 and json.loads(r.read(1024)).get("app")==APP
    except (OSError,http.client.HTTPException,ValueError,AttributeError):
        return False
    finally:
        c.close()


def stop(port):
    """只向标识匹配的本机样片室请求正常关闭；不按进程名或端口结束程序。"""
    if not running(port):
        return
    c=http.client.HTTPConnection(HOST,port,timeout=15)
    try:
        c.request("GET","/api/library")
        token=json.loads(c.getresponse().read())["token"]
        c.request("POST","/api/stop",body=b"",headers={
            "Origin":f"http://{HOST}:{port}","X-Room-Token":token})
        r=c.getresponse()
        r.read()
        if r.status!=200:
            raise SystemExit("无法关闭样片室，请检查是否有正在进行的文件操作。")
    finally:
        c.close()
    until=time.monotonic()+8
    while running(port):
        if time.monotonic()>until:
            raise SystemExit("样片室正忙，请稍后再试。")
        time.sleep(.14)


def launch(args,work):
    script=Path(sys.argv[0]).resolve()
    argv=[sys.executable,"-B",str(script),"--port",str(args.port),"--art",str(args.art.resolve()),
          "--temp",str(args.temp.resolve()),"--research",str(args.research.resolve())]
    with (work/"launch.log").open("ab") as log:
        p=subprocess.Popen(argv,cwd=script.parent,creationflags=HIDDEN,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=subprocess.STDOUT)
    until=time.monotonic()+60
    while not running(args.port):
        if p.poll() is not None or time.monotonic()>until:
            raise SystemExit(f"样片室暂未启动，请检查 {work/'launch.log'}")
        time.sleep(.15)


def main():
    parser=argparse.ArgumentParser(description="本机样片放映与文件管理")
    parser.add_argument("--art",type=Path,default=Path("D:/CODE/Project/_Artifacts/shiyun-gacha"))
    parser.add_argument("--research",type=Path,default=Path("D:/CODE/Project/.worktrees/shiyun-recruit-research/art"))
    parser.add_argument("--temp",type=Path,default=Path("D:/CODE/temp/shiyun-gacha"))
    parser.add_argument("--port",type=int,default=PORT)
    parser.add_argument("--open",action="store_true",help="在浏览器打开样片室")
    command=parser.add_mutually_exclusive_group()
    command.add_argument("--background",action="store_true",help="后台启动，重复打开不重复运行")
    command.add_argument("--stop",action="store_true",help="关闭当前端口上的样片室")
    args=parser.parse_args()
    if args.stop:
        return stop(args.port)
    url=f"http://{HOST}:{args.port}/"
    if running(args.port):
        if args.open: webbrowser.open(url)
        return
    from vault import Vault
    work=args.temp/"screening-room"
    work.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(filename=work/"server.log",encoding="utf8",format="%(asctime)s %(message)s",level=logging.INFO)
    if args.background:
        launch(args,work)
        if args.open: webbrowser.open(url)
        return
    vault=Vault(args.art,args.research,args.temp,args.art/"screening-room")
    with Room((HOST,args.port),vault,work/"posters") as httpd:
        logging.info("Serving %s",url)
        if args.open: webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            logging.info("Stopped %s",url)

if __name__=="__main__":
    main()
