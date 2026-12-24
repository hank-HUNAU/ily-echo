# -*- coding: utf-8 -*-
"""v5.0 纯播放器验收：列表分组/收藏/播放/歌词同步/点击跳转/循环/下载离线/SW Range 206/离线模式。
   服务器必须支持 HTTP Range（media seek 假阴性教训，见 2026-12-24 日志）。"""
import http.server, socketserver, threading, sys, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
OUT = ROOT / "_p1_shots"
OUT.mkdir(exist_ok=True)
PORT = 8135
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
        except OSError:
            self.send_error(404); return None
        size = os.fstat(f.fileno()).st_size
        m = re.match(r'bytes=(\d*)-(\d*)', self.headers['Range'])
        start = int(m.group(1) or 0)
        end = int(m.group(2)) if m.group(2) else size-1
        end = min(end, size-1)
        self.send_response(206)
        self.send_header('Content-Type', self.guess_type(path))
        self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length', str(end-start+1))
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers()
        f.seek(start)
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
    # 注意：is_mobile=True 会触发移动端 autoplay 策略，--autoplay-policy 失效 → play() 被拒（假阴性）
    ctx.add_init_script("try{localStorage.clear();}catch(e){}")   # 首载前清 storage，免 reload 竞态
    p = ctx.new_page(); errs=[]
    p.on("pageerror", lambda e: errs.append(str(e)[:200]))

    print("=== 1 列表页：课本分组 + 96 卡 + 迷你条 ===")
    p.goto(BASE + "#/list", wait_until="load")
    p.wait_for_timeout(2200)
    a = p.evaluate("""() => ({
      books:[...document.querySelectorAll('.bookhead b')].map(x=>x.textContent),
      cards:document.querySelectorAll('.lcard').length,
      tabs:[...document.querySelectorAll('.tabs button')].map(x=>x.textContent.trim()),
      mini:!!document.querySelector('.mini')})""")
    check("课本分组=新概念英语2", a["books"]==["新概念英语 2"], a["books"])
    check("96 课卡片", a["cards"]==96, a["cards"])
    check("全部/收藏 tab", len(a["tabs"])==2 and "收藏" in a["tabs"][1], a["tabs"])
    check("标题懒填充", p.evaluate("()=>document.querySelector('.lcard .meta b').textContent")!="L01")
    p.screenshot(path=str(OUT/"v50_list.png"))

    print("=== 2 收藏：点亮 L02/L05 → 收藏 tab 过滤 ===")
    p.evaluate("""() => { document.querySelectorAll('.lcard .star')[1].click(); }""")
    p.wait_for_timeout(400)
    p.evaluate("""() => { document.querySelectorAll('.lcard .star')[4].click(); }""")
    p.wait_for_timeout(600)
    p.evaluate("""() => { document.querySelectorAll('.tabs button')[1].click(); }""")
    p.wait_for_timeout(900)
    f = p.evaluate("""() => ({cards:document.querySelectorAll('.lcard').length,
      stars:[...document.querySelectorAll('.lcard .star.on')].length,
      stored:JSON.parse(localStorage.getItem('pe_fav')||'[]')})""")
    check("收藏过滤 2 张卡", f["cards"]==2, f)
    check("pe_fav=[2,5]", f["stored"]==[2,5], f["stored"])
    p.screenshot(path=str(OUT/"v50_fav.png"))

    print("=== 3 播放页：结构/歌词/续播 ===")
    p.evaluate("() => { location.hash='#/play?n=1'; }")
    p.wait_for_timeout(1800)
    a3 = p.evaluate("""() => ({
      title:(document.querySelector('.ptitle b')||{}).textContent,
      rows:document.querySelectorAll('.lrow').length,
      d0:document.querySelectorAll('.lrow.d0').length,
      cover:!!document.querySelector('.cover'),
      ctl:document.querySelectorAll('.pctl button').length,
      loop:(document.querySelector('[data-act=loop]')||{}).textContent})""")
    check("标题=A Private Conversation", a3["title"]=="A Private Conversation", a3["title"])
    check("正文歌词行（sentences[1..]）", a3["rows"]==16, a3["rows"])
    check("当前行 d0 唯一", a3["d0"]==1)
    check("封面/三键/循环默认开", a3["cover"] and a3["ctl"]==3 and "开" in a3["loop"], a3)
    p.screenshot(path=str(OUT/"v50_play_cover.png"))

    print("=== 4 歌词同步：点击跳转第3句 → d0 跟随 + 渐淡 ===")
    p.evaluate("""() => { setView('lyr'); document.querySelectorAll('.lrow')[2].click(); }""")
    p.wait_for_timeout(800)
    a4 = p.evaluate("""() => ({now:+document.querySelector('.lrow.d0').dataset.si,
      ct:+document.getElementById('au').currentTime.toFixed(2),
      t:CUR.data.sentences[3].t,
      view:document.getElementById('lyrview').classList.contains('on'),
      playing:!document.getElementById('au').paused})""")
    check("jump 第3句高亮跟随", a4["now"]==3, a4)
    check("播放中+歌词视图", a4["view"] and a4["playing"], a4)
    fade = p.evaluate("""() => {
      const rows=[...document.querySelectorAll('.lrow')];
      const act=rows.filter(r=>r.classList.contains('d0')).length;
      const faded=rows.filter(r=>r.classList.contains('d3')||r.classList.contains('d4')).length;
      return {act, faded};
    }""")
    check("歌词渐淡行存在", fade["act"]==1 and fade["faded"]>=6, fade)
    p.screenshot(path=str(OUT/"v50_play_lyr.png"))

    print("=== 5 循环语义：句内回跳 + 循环开启时句外 seek 被拉回（正确行为）===")
    p.evaluate("""() => { const b=CUR.data.sentences[3]; document.getElementById('au').currentTime=b.t2-0.05; }""")
    p.wait_for_timeout(700)
    lp = p.evaluate("() => ({ct:+document.getElementById('au').currentTime.toFixed(2), t:CUR.data.sentences[3].t})")
    check("循环回跳到句首", lp["ct"] < lp["t"]+0.8, lp)
    # 循环开启时 seek 到别的句 → 被拉回当前循环句（语义验证）
    p.evaluate("() => { document.getElementById('au').currentTime=60; }")
    p.wait_for_timeout(500)
    pull = p.evaluate("() => +document.getElementById('au').currentTime.toFixed(2)")
    check("循环开启时句外 seek 被拉回", pull < 40, pull)
    p.evaluate("() => { document.querySelector('[data-act=loop]').click(); }")   # 关循环
    p.wait_for_timeout(300)
    p.evaluate("() => { document.querySelectorAll('.lrow')[5].click(); }")
    p.wait_for_timeout(700)
    j = p.evaluate("""() => ({si:CUR.si, ct:+document.getElementById('au').currentTime.toFixed(2),
      t:CUR.data.sentences[6].t, loop:(document.querySelector('[data-act=loop]')||{}).textContent})""")
    check("关循环后点第6句 → si=6", j["si"]==6 and "关" in j["loop"], j)
    check("seek 落位", abs(j["ct"]-j["t"])<0.9, (j["ct"], j["t"]))

    print("=== 6 上下滑切课 / 迷你条消失 ===")
    p.evaluate("""() => { stepLesson(1); }""")
    p.wait_for_timeout(1200)
    s6 = p.evaluate("""() => ({hash:location.hash,
      title:(document.querySelector('.ptitle b')||{}).textContent,
      mini:hidden=document.body.classList.contains('playing')})""")
    check("切到 L02", s6["hash"]=="#/play?n=2" and s6["title"]!="", s6)
    check("播放页无迷你条", s6["mini"])
    p.evaluate("() => location.hash='#/list'")
    p.wait_for_timeout(900)
    s62 = p.evaluate("() => ({mini:!!document.querySelector('.mini'), t:(document.querySelector('.mini .mm b')||{}).textContent})")
    check("列表页迷你条=最后播放", s62["mini"] and "Breakfast" in (s62["t"] or ""), s62)

    print("=== 7 下载离线：96 音频入 Cache ===")
    p.evaluate("""() => { document.querySelectorAll('.tabs button')[0].click(); }""")
    p.wait_for_timeout(500)
    p.evaluate("""() => { document.querySelector('.dlbtn').click(); }""")
    ok_dl=False
    for _ in range(60):
        p.wait_for_timeout(1000)
        done=p.evaluate("""() => { const b=document.querySelector('.dlbtn');
          return b&&b.classList.contains('done'); }""")
        if done: ok_dl=True; break
    check("下载完成（≤60s）", ok_dl)
    cnt = p.evaluate("""async () => (await (await caches.open('pe-audio-v5')).keys()).length""")
    check("Cache 96 条音频", cnt==96, cnt)

    print("=== 8 SW Range 206（离线 seek 的基础）===")
    sw_on = p.evaluate("""async () => {
      const r = await fetch('audio/L01.mp3', {headers:{Range:'bytes=200-1200'}});
      return {st:r.status, cr:r.headers.get('Content-Range'), len:(await r.arrayBuffer()).byteLength};
    }""")
    check("SW 返回 206", sw_on["st"]==206, sw_on)
    check("Content-Range 正确", sw_on["cr"]=="bytes 200-1200/"+str(sw_on["cr"].split("/")[1]) if sw_on["cr"] else False, sw_on["cr"])
    check("切片长度 1001", sw_on["len"]==1001, sw_on["len"])

    print("=== 9 离线模式：断网重载 → 列表/播放可用 ===")
    ctx.set_offline(True)
    p.goto(BASE + "#/list", wait_until="load"); p.reload(wait_until="load"); p.wait_for_timeout(2500)
    off1 = p.evaluate("""() => ({cards:document.querySelectorAll('.lcard').length,
      title:(document.querySelector('.lcard .meta b')||{}).textContent})""")
    check("离线列表 96 卡", off1["cards"]==96, off1)
    p.evaluate("() => { location.hash='#/play?n=3'; }")
    p.wait_for_timeout(1800)
    off2 = p.evaluate("""() => ({title:(document.querySelector('.ptitle b')||{}).textContent,
      rows:document.querySelectorAll('.lrow').length,
      cached:(document.querySelector('.ptitle span')||{}).textContent})""")
    check("离线播放页可开", off2["rows"]>0, off2)
    check("离线标题加载（pe-data）", off2["title"] and off2["title"]!="L03", off2["title"])
    check("显示已离线角标", "已离线" in (off2["cached"] or ""), off2["cached"])
    p.screenshot(path=str(OUT/"v50_offline.png"))
    ctx.set_offline(False)

    print("=== pageerror ===")
    check("无 JS 错误", not errs, errs)

    b.close(); srv.shutdown()
print("\n==== 总结：%s ====" % ("全部通过 ✓" if not fails else "失败 %d 项：%s" % (len(fails), fails)))
sys.exit(1 if fails else 0)
