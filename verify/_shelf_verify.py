# -*- coding: utf-8 -*-
"""书架 v5.2 验收：书架大标题+继续学习卡+3列封面 / 专辑页(封面+三按钮+节目·详情+工具行+节目列表) / 播放返回 / 新图标。"""
import http.server, socketserver, threading, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
OUT = ROOT / "_p1_shots"; OUT.mkdir(exist_ok=True)
PORT = 8141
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

    print("=== 1 书架页（大标题 + 封面网格） ===")
    p.goto(BASE, wait_until="load")
    p.wait_for_timeout(1200)
    a = p.evaluate("""() => ({
      title:document.querySelector('.shelf-title')?.textContent,
      shelf:document.querySelectorAll('.sbook').length,
      names:[...document.querySelectorAll('.sbook .bt')].map(x=>x.textContent),
      covers:[...document.querySelectorAll('.sbook .bk img')].map(x=>({src:x.getAttribute('src'),ok:x.complete&&x.naturalWidth>0})),
      soon:document.querySelectorAll('.sbook .bk .soon').length,
      act:[...document.querySelectorAll('.sbook')].map(x=>x.dataset.act),
      cont:document.querySelectorAll('.cont-card').length,
      cols:getComputedStyle(document.querySelector('.shelf-grid')).gridTemplateColumns.split(' ').length
    })""")
    check("书架大标题", a["title"]=="书架", a["title"])
    check("书架 2 本书", a["shelf"]==2, a["shelf"])
    check("3 列网格", a["cols"]==3, a["cols"])
    check("书名 NCE2/NCE1", a["names"]==["新概念英语 2","新概念英语 1"], a["names"])
    check("NCE2 封面加载", a["covers"][0]["ok"] and "nce2_book.jpg" in a["covers"][0]["src"], a["covers"][0])
    check("NCE1 封面加载", a["covers"][1]["ok"] and "nce1_book.jpg" in a["covers"][1]["src"], a["covers"][1])
    check("NCE1 制作中遮罩", a["soon"]==1 and a["act"]==["book","soon"], a["soon"])
    check("首访无继续学习卡", a["cont"]==0, a["cont"])
    p.screenshot(path=str(OUT/"shelf_v52.png"), full_page=True)

    print("=== 2 点 NCE2 书 → 专辑详情页 ===")
    p.click('.sbook[data-act="book"]')
    p.wait_for_timeout(1300)
    a = p.evaluate("""() => ({
      hash:location.hash,
      headTitle:document.querySelector('.ltop h1')?.textContent,
      albumName:document.querySelector('.album-head .am b')?.textContent,
      coverOk:(()=>{const i=document.querySelector('.album-head .acv img');return i&&i.complete&&i.naturalWidth>0;})(),
      acts:[...document.querySelectorAll('.album-acts button')].map(x=>x.textContent.trim()),
      tabs:[...document.querySelectorAll('.album-tabs button')].map(x=>x.textContent.trim()),
      tools:[...document.querySelectorAll('.ep-tools')].map(x=>x.textContent.trim()),
      rows:document.querySelectorAll('.ep-row').length,
      firstTitle:document.querySelector('.ep-row .em b')?.textContent,
      firstDur:document.querySelector('.ep-row .edur')?.textContent
    })""")
    check("hash=#/list?c=nce2", a["hash"]=="#/list?c=nce2", a["hash"])
    check("顶栏=专辑", a["headTitle"]=="专辑", a["headTitle"])
    check("专辑名=新概念英语 2", a["albumName"]=="新概念英语 2", a["albumName"])
    check("专辑大封面加载", a["coverOk"])
    check("订阅/分享/下载三按钮", len(a["acts"])==3 and "订阅" in a["acts"][0] and "分享" in a["acts"][1] and "下载" in a["acts"][2], a["acts"])
    check("节目(96)/详情 tab", a["tabs"]==["节目 (96)","详情"], a["tabs"])
    check("全部播放/倒序/选集工具行", len(a["tools"])==1 and "全部播放" in a["tools"][0] and "倒序" in a["tools"][0] and "选集" in a["tools"][0], a["tools"])
    check("节目列表 96 行", a["rows"]==96, a["rows"])
    check("课名懒填充", a["firstTitle"]!="L01", a["firstTitle"])
    check("时长填充", bool(a["firstDur"]), a["firstDur"])
    p.screenshot(path=str(OUT/"album_v52.png"), full_page=True)

    print("=== 3 专辑交互：详情/订阅/倒序 ===")
    p.click('.album-tabs [data-act="albtab"][data-v="detail"]')
    p.wait_for_timeout(300)
    check("详情 tab 切换", p.evaluate("()=>!!document.querySelector('.ep-detail') && document.querySelectorAll('.ep-row').length===0"))
    p.click('.album-tabs [data-act="albtab"][data-v="eps"]')
    p.wait_for_timeout(300)
    p.click('.album-acts [data-act="asub"]')
    p.wait_for_timeout(300)
    check("订阅切换", "已订阅" in p.evaluate("()=>document.querySelector('[data-act=asub]').textContent"))
    p.click('.ep-tools [data-act="desc"]')
    p.wait_for_timeout(300)
    check("倒序首行=96", p.evaluate("()=>document.querySelector('.ep-row .eno').textContent")=="96")
    p.click('.ep-tools [data-act="desc"]')
    p.wait_for_timeout(300)
    check("恢复正序首行=01", p.evaluate("()=>document.querySelector('.ep-row .eno').textContent")=="01")

    print("=== 4 返回书架 ===")
    p.click('.backbtn')
    p.wait_for_timeout(400)
    check("返回书架", p.evaluate("()=>location.hash==='#/shelf' && document.querySelectorAll('.sbook').length===2"))

    print("=== 5 NCE1 占位点击无跳转 ===")
    p.click('.sbook[data-act="soon"]')
    p.wait_for_timeout(300)
    check("NCE1 点击不跳转", p.evaluate("()=>location.hash==='#/shelf'"))

    print("=== 6 播放页 + 继续学习卡 + 返回目录 ===")
    p.click('.sbook[data-act="book"]')
    p.wait_for_timeout(400)
    p.click('.ep-row[data-no="1"]')
    p.wait_for_timeout(700)
    check("进入播放页", p.evaluate("()=>location.hash==='#/play?n=1' && document.body.classList.contains('playing')"))
    p.click('[data-act="back"]')
    p.wait_for_timeout(500)
    a = p.evaluate("()=>({hash:location.hash,rows:document.querySelectorAll('.ep-row').length})")
    check("播放返回专辑页", a["hash"]=="#/list?c=nce2" and a["rows"]==96, a)
    p.click('.backbtn')
    p.wait_for_timeout(400)
    check("书架出现继续学习卡", p.evaluate("()=>document.querySelectorAll('.cont-card').length===1"))

    print("=== 7 新图标 ===")
    a = p.evaluate("""() => ({
      icon192:document.querySelector('link[rel=manifest]')?.getAttribute('href'),
      apple:document.querySelector('link[rel=apple-touch-icon]')?.getAttribute('href')
    })""")
    check("manifest/apple-touch-icon 链接", a["icon192"]=="manifest.json" and a["apple"]=="apple-touch-icon.png", a)

    print("=== 8 JS 错误 ===")
    check("无 pageerror", len(errs)==0, errs)

    b.close()
srv.shutdown()
print("\n结果：", "全部通过" if not fails else "FAIL "+str(fails))
sys.exit(1 if fails else 0)
