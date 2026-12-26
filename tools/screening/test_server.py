"""只对临时媒体架启动 HTTP 服务。承诺的是真实字节、可拖动的区间、安全的本机文件操作。"""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import quote

from room_server import Room
from vault import file_revision


class Fixture:
    warnings = []

    def __init__(self, root):
        self.root=root
        self.file=root / "试放 01.mp4"
        self.file.write_bytes(bytes(range(100)))
        self.changes=[]
        self.reads=self.checks=0
        self.inbox=self.new=False
        self.revision=None

    def path(self, key):
        if key!="first":
            raise KeyError(key)
        return self.file

    def reconcile(self):
        self.checks+=1
        changed=self.new!=self.inbox
        self.new=self.inbox
        return changed

    def items(self, refresh=False):
        self.reads+=1
        result=[dict(id="first", filename=self.file.name, title="试放",
                     poster=.35, duration=.5, chapters=[dict(t=0,label="开始")])]
        info=self.file.stat()
        result[0].update(revision=self.revision or file_revision(info),mtime=info.st_mtime,
                         title="试放",version="V16",trashed=False)
        if self.new: result.append(dict(result[0], id="new"))
        return result

    def change(self, key, action, data):
        self.path(key)
        self.changes.append((key, action, data))
        return dict(self.items()[0], **data)

    def import_file(self, filename, version, source, size):
        self.changes.append((filename,version,source.read(size)))
        return self.items()[0]


class ScreeningHTTP(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.fixture=Fixture(Path(d.name))
        self.server=Room(("127.0.0.1",0), self.fixture, Path(d.name)/"preview")
        self.addCleanup(self.server.server_close)
        self.worker=threading.Thread(target=self.server.serve_forever,args=(.03,),daemon=True)
        self.worker.start()
        self.addCleanup(self.server.shutdown)
        self.origin="http://127.0.0.1:%d"%self.server.server_port

    def call(self,path,method="GET",body=None,**head):
        conn=http.client.HTTPConnection(*self.server.server_address,timeout=3)
        try:
            conn.request(method,path,body,head)
            r=conn.getresponse()
            return r.status,dict(r.getheaders()),r.read()
        finally:
            conn.close()

    def auth(self):
        status,h,data=self.call("/api/library")
        self.assertEqual(status,200)
        self.assertNotIn("Access-Control-Allow-Origin",h)
        doc=json.loads(data)
        self.assertEqual(doc["items"][0]["filename"],"试放 01.mp4")
        self.assertNotIn(str(self.fixture.root),data.decode())
        return {"Origin":self.origin,"X-Room-Token":doc["token"]}

    def test_start_screen_and_recently_changed_static_modules_are_local(self):
        import re
        status,h,html=self.call("/")
        self.assertEqual(status,200)
        self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
        references=re.findall(r'(?:href|src)="([^"#]+)"',html.decode("utf8"))
        self.assertGreaterEqual(len(references),3)
        for ref in references:
            self.assertNotIn("://",ref)
            self.assertEqual(self.call("/"+ref.lstrip("/"))[0],200,ref)
        self.assertEqual(self.call("/room_server.py")[0],404)

    def test_seek_ranges_match_local_bytes_even_on_suffix_and_head(self):
        p="/api/file/first"
        for header,start,stop in [("bytes=2-19",2,20),("bytes=75-",75,100),
                                  ("bytes=-7",93,100),("bytes=99-190",99,100)]:
            code,h,body=self.call(p,Range=header)
            self.assertEqual(code,206)
            self.assertEqual(body,bytes(range(start,stop)))
            self.assertEqual(h["Content-Range"],f"bytes {start}-{stop-1}/100")
            self.assertEqual(h["Content-Type"],"video/mp4")
        code,h,body=self.call(p+"?download=1","HEAD")
        self.assertEqual((code,h["Content-Length"],body),(200,"100",b""))
        self.assertIn(quote(self.fixture.file.name),h["Content-Disposition"])
        for bad in ("bytes=100-","bytes=9-1","bytes=-0","bytes=0-2,5-8"):
            code,h,body=self.call(p,Range=bad)
            self.assertEqual((code,h.get("Content-Range")),(416,"bytes */100"))

    def versioned(self):
        stat=self.fixture.file.stat()
        self.fixture.revision="-".join(f"{v:x}" for v in (stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns))
        return self.auth()

    def test_late_ranges_and_thumbnails_never_load_a_different_edition(self):
        self.versioned()
        file="/api/file/first"
        requests=[(file+"?v=obsolete",{"Range":"bytes=1-3"}),
                  (file+"?download=1&v=obsolete",{}),("/api/thumb/first?v=obsolete",{})]
        for route,headers in requests:
            with self.subTest(route=route):
                self.assertEqual(self.call(route,**headers)[0],409)
        for suffix in ("","?v="+self.fixture.revision,"?v="+str(self.fixture.file.stat().st_mtime)):
            code,_,data=self.call(file+suffix,Range="bytes=1-3")
            self.assertEqual((code,data),(206,bytes([1,2,3])))

    def test_compare_open_descriptor_before_sending_any_replacement_bytes(self):
        self.versioned()
        path=self.fixture.file
        tmp=path.with_name("other.mp4")
        tmp.write_bytes(b"other")
        tmp.replace(path)
        code,_,data=self.call("/api/file/first?v="+self.fixture.revision)
        self.assertEqual(code,409)
        self.assertNotEqual(data,b"other")

    def test_stale_dialog_cannot_write_through_a_newer_record(self):
        h=self.versioned()
        old=dict(revision=self.fixture.revision,version="V15",title="试放",
                 filename=self.fixture.file.name,trashed=False)
        req=dict(id="first",action="trash",data={},ifMatch=old)
        self.assertEqual(self.call("/api/change","POST",json.dumps(req),**h)[0],409)
        self.assertEqual(self.fixture.changes,[])
        old.update(version="V16")
        self.assertEqual(self.call("/api/change","POST",json.dumps(req),**h)[0],200)

    def test_download_keeps_the_friendly_name_in_the_bin(self):
        original=self.fixture.file.name
        self.auth()
        self.fixture.file=self.fixture.file.rename(self.fixture.root/("private-id-"+original))
        status,h,_=self.call("/api/file/first?download=1")
        self.assertEqual(status,200)
        self.assertEqual(h["Content-Disposition"],"attachment; filename*=UTF-8''"+quote(original))

    def test_no_arbitrary_disk_or_cross_site_actions(self):
        for path in ("/../room_server.py","/api/file/x","/api/file/..%2fapp.py",
                     "/api/thumb/first?at=12","/api/file/first/extra","/api/file/.env"):
            self.assertIn(self.call(path)[0],(400,404))
        self.assertEqual(self.call("/api/library",Host="evil.test")[0],403)
        h=self.auth()
        for bad in ({},{"Origin":self.origin},{**h,"Origin":"https://other.test"}):
            self.assertEqual(self.call("/api/change","POST",b"{}",**bad)[0],403)
        self.assertEqual(self.fixture.changes,[])
        self.assertIn(self.call("/api/change")[0],(404,405))

    def test_following_a_link_from_chat_only_opens_the_public_shell(self):
        external={"Sec-Fetch-Site":"cross-site","Sec-Fetch-Mode":"navigate","Sec-Fetch-Dest":"document"}
        self.assertEqual(self.call("/",**external)[0],200)
        for path in ("/api/library","/api/file/first","/api/thumb/first"):
            self.assertEqual(self.call(path,**external)[0],403)
        self.assertEqual(self.call("/",**{**external,"Sec-Fetch-Dest":"iframe"})[0],403)

    def test_same_size_atomic_replace_cannot_reuse_a_stale_poster(self):
        import os
        from subprocess import CompletedProcess
        from unittest.mock import patch
        clip=self.fixture.file
        old=clip.stat()
        with patch("room_server.subprocess.run",side_effect=[
            CompletedProcess([],0,b"\xff\xd8before"),CompletedProcess([],0,b"\xff\xd8after")
        ]) as snap:
            self.assertEqual(self.call("/api/thumb/first")[2],b"\xff\xd8before")
            self.assertEqual(self.call("/api/thumb/first")[2],b"\xff\xd8before")
            sibling=clip.with_name("new.mp4")
            sibling.write_bytes(bytes(reversed(range(100))))
            os.utime(sibling,ns=(old.st_atime_ns,old.st_mtime_ns))
            sibling.replace(clip)
            self.server.catalog(refresh=True)  # 模拟编目已发现新文件；旧缓存此时仍在。
            self.assertEqual(self.call("/api/thumb/first")[2],b"\xff\xd8after")
            self.assertEqual(snap.call_count,2)

    def test_new_release_changes_only_the_lightweight_revision(self):
        from unittest.mock import patch
        with patch("room_server.time.monotonic",return_value=412.0) as now:
            doc=json.loads(self.call("/api/library")[2])
            rev=doc["revision"]
            self.assertTrue(isinstance(rev,str) and rev)
            since="/api/library?since="+quote(rev)
            checks=self.fixture.checks
            # 两个页面共用这一轮采样，不重新深拷贝几万条 PTS。
            self.fixture.inbox=True
            now.return_value+=.1
            code,h,data=self.call(since)
            self.assertEqual((code,data),(204,b""))
            self.assertEqual(h["Cache-Control"],"no-store")
            self.assertEqual(self.fixture.checks,checks)
            self.assertEqual(self.fixture.reads,1)
            now.return_value+=3
            status,_,data=self.call(since)
            fresh=json.loads(data)
            self.assertEqual(status,200)
            self.assertNotEqual(fresh["revision"],rev)
            self.assertEqual([r["id"] for r in fresh["items"]],["first","new"])
            self.assertEqual(fresh["token"],doc["token"])
            self.assertEqual(self.call(since)[0],200)
            now.return_value+=3
            newer="/api/library?since="+quote(fresh["revision"])
            self.assertEqual(self.call(newer)[0],204)
            self.assertEqual(self.fixture.checks,checks+2)

    def test_browser_changes_and_manual_refresh_reach_other_tabs(self):
        doc=json.loads(self.call("/api/library")[2])
        h={"Origin":self.origin,"X-Room-Token":doc["token"]}
        for route,payload in [
            ("/api/change",json.dumps({"id":"first","action":"update","data":{"favorite":True}})),
            ("/api/import",b"contents"),
            ("/api/refresh",b"")
        ]:
            with self.subTest(route=route):
                url="/api/library?since="+quote(doc["revision"])
                self.assertEqual(self.call(url)[0],204)
                status,_,result=self.call(route,"POST",payload,**h)
                self.assertIn(status,(200,201))
                status,_,result=self.call(url)
                self.assertEqual(status,200)
                fresh=json.loads(result)
                self.assertNotEqual(fresh["revision"],doc["revision"])
                doc=fresh

    def test_metadata_and_binary_import_have_separate_inputs(self):
        h=self.auth()
        patch=dict(id="first", action="update", data={"favorite":True})
        status,headers,raw=self.call("/api/change","POST",json.dumps(patch),
                                      **h,**{"Content-Type":"application/json"})
        self.assertEqual(status,200)
        self.assertTrue(json.loads(raw)["item"]["favorite"])
        self.assertEqual(self.fixture.changes,[("first","update",{"favorite":True})])
        body=b"\x00sample\r\n"
        code,_,_=self.call("/api/import","POST",body,**h,
                            **{"Content-Type":"application/octet-stream","X-Filename":quote("早餐.mp4"),"X-Version":"V16"})
        self.assertIn(code,(200,201))
        self.assertEqual(self.fixture.changes[-1],("早餐.mp4","V16",body))

if __name__ == "__main__":
    unittest.main()
