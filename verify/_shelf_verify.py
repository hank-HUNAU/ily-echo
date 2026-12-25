# -*- coding: utf-8 -*-
"""书架改造验收（v5.1）：默认书架 2 本书 / NCE2 封面+96课 / NCE1 占位封面 / 点书进目录 / 返回书架 / 播放返回目录。"""
import http.server, socketserver, threading, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
OUT = ROOT / "_p1_shots"; OUT.mkdir(exist_ok=True)
PORT = 8139
BASE = f"http://127.0.0.1:{PORT}/index.html"

class _RangeFile:
    def __init__(self, f, n): self.f=f; self.n=n
    def read(self, n=-1):
        if self.n<=0: return b''
        d=self.f.read(min(n if n>0 else self.n, self.n)); self.n-=len(d); return d
    def close(self): self.f.close()

class RangeHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_head(self):
        path = self.translate_path(self.path)
        if not (os.path.isfile(path) and self.headers.get('Range')):
            return super().send_head()
        try: f = open(path, 'rb')
        except OSError: self.send_error(404); return None
        size = os.fstat(f.fileno()).st_size
        m = re.match(r'bytes=(\d*)-(\d*)', self.headers['Range'])
        start = int(m.group(1) or 0); end = int(m.group(2)) if m.group(2) else size-1
        end = min(end, size-1)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length', str(end-start+1))
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers(); f.seek(start)
        return _RangeFile(f, end-start+1)

class Q(RangeHandler):
    def __init__(self, *a, **kw): super().__init__(*a, directory=str(ROOT), **kw)
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(("127.0.0.1", PORT), Q)
threading.Thread(target=srv.serve_forever, daemon=True).start()

fails=[]
def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ")+name+("  "+str(detail) if detail else ""))
    if not ok: fails.append(name+" "+str(detail))

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True,
                           args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width":412,"height":892}, has_touch=True)
    ctx.add_init_script("try{localStorage.clear();}catch(e){}")
    p = ctx.new_page(); errs=[]
    p.on("pageerror", lambda e: errs.append(str(e)[:200]))

    print("=== 1 默认页=书架：2 本书封面 ===")
    p.goto(BASE, wait_until="load")
    p.wait_for_timeout(1200)
    a = p.evaluate("""() => ({
      hash:location.hash,
      shelf:document.querySelectorAll('.sbook').length,
      names:[...document.querySelectorAll('.sbook .bt')].map(x=>x.textContent),
      covers:[...document.querySelectorAll('.sbook .bk img')].map(x=>({src:x.getAttribute('src'),ok:x.complete&&x.naturalWidth>0})),
      badges:[...document.querySelectorAll('.sbook .bk .badge,.sbook .bk .soon')].map(x=>x.textContent),
      act:[...document.querySelectorAll('.sbook')].map(x=>x.dataset.act)
    })""")
    check("默认页=书架(空hash或#/shelf)", a["hash"] in ("","#/shelf"), a["hash"])
    check("书架 2 本书", a["shelf"]==2, a["shelf"])
    check("书名 NCE2/NCE1", a["names"]==["新概念英语 2","新概念英语 1"], a["names"])
    check("NCE2 封面加载成功", a["covers"][0]["ok"] and "nce2_book.jpg" in a["covers"][0]["src"], a["covers"][0])
    check("NCE1 封面加载成功", a["covers"][1]["ok"] and "nce1_book.jpg" in a["covers"][1]["src"], a["covers"][1])
    check("NCE2 96课角标", a["badges"][0]=="96 课", a["badges"])
    check("NCE1 制作中占位", a["badges"][1]=="制作中" and a["act"]==["book","soon"], a["badges"], )
    p.screenshot(path=str(OUT/"shelf_v51_b.png"), full_page=True)

    print("=== 2 点击 NCE2 书 → 96 课目录 ===")
    p.click('.sbook[data-act="book"]')
    p.wait_for_timeout(1200)
    a = p.evaluate("""() => ({
      hash:location.hash,
      cards:document.querySelectorAll('.lcard').length,
      title:document.querySelector('.ltop h1')?.textContent,
      back:!!document.querySelector('.backbtn'),
      tabs:[...document.querySelectorAll('.tabs button')].map(x=>x.textContent.trim()),
      dl:!!document.querySelector('.dlbtn'),
      firstTitle:document.querySelector('.lcard .meta b')?.textContent
    })""")
    check("hash=#/list?c=nce2", a["hash"]=="#/list?c=nce2", a["hash"])
    check("目录 96 课", a["cards"]==96, a["cards"])
    check("目录标题=新概念英语 2", a["title"]=="新概念英语 2", a["title"])
    check("返回书架按钮", a["back"])
    check("全部/收藏 tab + 下载离线", len(a["tabs"])==2 and a["dl"], a["tabs"])
    check("课标题懒填充", a["firstTitle"]!="L01", a["firstTitle"])
    p.screenshot(path=str(OUT/"shelf_list_v51_b.png"), full_page=True)

    print("=== 3 目录 → 返回书架 ===")
    p.click('.backbtn')
    p.wait_for_timeout(500)
    check("返回书架", p.evaluate("()=>location.hash==='#/shelf' && document.querySelectorAll('.sbook').length===2"))

    print("=== 4 NCE1 占位点击无跳转 ===")
    p.click('.sbook[data-act="soon"]')
    p.wait_for_timeout(300)
    check("NCE1 点击不跳转", p.evaluate("()=>location.hash==='#/shelf'"))

    print("=== 5 播放页返回 → 目录（非书架） ===")
    p.click('.sbook[data-act="book"]')
    p.wait_for_timeout(500)
    p.click('.lcard[data-no="1"]')
    p.wait_for_timeout(700)
    check("进入播放页", p.evaluate("()=>location.hash==='#/play?n=1' && document.body.classList.contains('playing')"))
    p.click('[data-act="back"]')
    p.wait_for_timeout(500)
    a = p.evaluate("()=>({hash:location.hash,cards:document.querySelectorAll('.lcard').length})")
    check("播放返回到目录", a["hash"]=="#/list?c=nce2" and a["cards"]==96, a)

    print("=== 6 JS 错误 ===")
    check("无 pageerror", len(errs)==0, errs)

    b.close()
srv.shutdown()
print("\n结果：", "全部通过" if not fails else "FAIL "+str(fails))
sys.exit(1 if fails else 0)
