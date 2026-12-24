# -*- coding: utf-8 -*-
"""12-24 拍板落地验收：字幕点击定位 · 循环态可见 · 防误触尺寸 · 曾答错标记 · 口径与文案残留。
   服务器必须支持 HTTP Range——media seek 依赖 Range，PlainHTTPRequestHandler 会导致 seek 失效（假阴性）。"""
import http.server, socketserver, threading, sys, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
OUT = ROOT / "_p1_shots"
OUT.mkdir(exist_ok=True)
PORT = 8126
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

SEED = """() => {
  const DAY=86400000, now=Date.now();
  const pr={_v:5,__v5:1,courses:{nce2:{
    "1":{stage:2,si:0,listened:{},shadow:{},hard:[],firstLearnAt:now-2*DAY,reviews:0,lastReviewAt:0,blindDone:true,blindWrong:true,retellDone:false,revDone:null,revMiss:0}
  }}};
  localStorage.setItem('el2_progress',JSON.stringify(pr));
  localStorage.setItem('el2_mycourses',JSON.stringify(['nce2']));
  localStorage.removeItem('el2_intro');
  localStorage.removeItem('el2_listen');
}"""

fails = []
def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + ("  " + str(detail) if detail else ""))
    if not ok: fails.append(name + " " + str(detail))

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True,
                           args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(viewport={"width": 420, "height": 900}, device_scale_factor=2, has_touch=True)
    p = ctx.new_page(); errs = []
    p.on("pageerror", lambda e: errs.append(str(e)[:200]))

    print("=== 1 播放页：looping 态 + 防误触尺寸 + 曾答错标记 ===")
    p.goto(BASE + "#/player?c=nce2&n=1", wait_until="load")
    p.evaluate(SEED); p.reload(wait_until="load"); p.wait_for_timeout(1500)
    a = p.evaluate("""() => {
      const main=document.querySelector('.pfmain'), mini=document.querySelector('.pfmini');
      return {loopClass:!!document.querySelector('.player-page.looping'),
        mainW:main?main.getBoundingClientRect().width:0,
        miniW:mini?mini.getBoundingClientRect().width:0,
        wrong:(document.querySelector('.ptitle div')||{}).textContent||'',
        lines:document.querySelectorAll('#plyrics .pline[data-act=plrjumpto]').length};
    }""")
    check("player-looping-class", a["loopClass"])
    check("pfmain-56px", abs(a["mainW"]-56)<1.5, a["mainW"])
    check("pfmini-40px", abs(a["miniW"]-40)<1.5, a["miniW"])
    check("曾答错标记", "曾答错" in a["wrong"], a["wrong"])
    check("字幕行带 plrjumpto", a["lines"]>=15, a["lines"])
    p.screenshot(path=str(OUT / "v1224_player.png"))

    print("=== 2 字幕点击定位：点第 3 句 → si==3 且 currentTime≈该句 t ===")
    r = p.evaluate("""() => {
      const AU=document.getElementById('au');
      const box=document.getElementById('plyrics');
      const el=box.querySelectorAll('.pline[data-act=plrjumpto]')[2];
      el.click();
      return {si:PLR.si, ct:AU.currentTime, t:PLR.data.sentences[3].t, playing:PLR.playing};
    }""")
    p.wait_for_timeout(300)
    r2 = p.evaluate("() => ({ct:document.getElementById('au').currentTime, now:+document.querySelector('.pline.now').dataset.si})")
    check("jump-si==3", r["si"]==3, r)
    check("jump-currentTime≈t", abs(r2["ct"]-r["t"])<0.8, (r2["ct"], r["t"]))
    check("jump-高亮跟随", r2["now"]==3, r2)
    check("jump-进入播放", r["playing"]==True)

    print("=== 3 循环回跳仍工作（回归）===")
    rv = p.evaluate("""() => {
      const AU=document.getElementById('au'); const b=PLR.data.sentences[3];
      AU.currentTime=b.t2-0.05; return {t2:b.t2, before:AU.currentTime};
    }""")
    p.wait_for_timeout(700)
    rv2 = p.evaluate("() => document.getElementById('au').currentTime")
    check("loop-回跳到句首", rv2 < rv["t2"]-0.5, (rv["before"], rv2))

    print("=== 4 课文页顶栏口径：16 句正文（L01 sentences=17，题干不算）===")
    p.goto(BASE + "#/lesson/1", wait_until="load"); p.wait_for_timeout(900)
    tip = p.evaluate("() => (document.querySelector('.tip')||{}).textContent||''")
    check("顶栏16句正文", "16 句正文" in tip, tip)

    print("=== 5 完成卡文案：习题 · 逐句精听（无跟读残留）===")
    p.evaluate("""() => {
      const raw=JSON.parse(localStorage.getItem('el2_progress'));
      if(raw.courses&&raw.courses.nce2&&raw.courses.nce2['1']) raw.courses.nce2['1'].stage=2;
      localStorage.setItem('el2_progress',JSON.stringify(raw));
    }""")
    p.goto(BASE + "#/lesson/1", wait_until="load"); p.reload(wait_until="load"); p.wait_for_timeout(900)
    dc = p.evaluate("""() => {
      const rows=[...document.querySelectorAll('.rcrow')].map(x=>x.textContent.trim());
      return {rows, html:document.body.innerText};
    }""")
    check("完成卡含'习题 · 逐句精听'", any("习题 · 逐句精听" in x for x in dc["rows"]), dc["rows"])
    check("完成卡无'跟读'", "跟读" not in (dc["rows"].join("|") if hasattr(dc["rows"],'join') else "".join(dc["rows"])), dc["rows"])
    p.screenshot(path=str(OUT / "v1224_done.png"))

    print("=== 6 CSS：loopPulse + prefers-reduced-motion 兜底 ===")
    css = p.evaluate("""() => {
      let s=''; for(const sh of document.styleSheets){ try{ for(const r of sh.cssRules) s+=r.cssText+'\\n'; }catch(e){} }
      return {pulse:s.includes('loopPulse'), rm:s.includes('prefers-reduced-motion')};
    }""")
    check("loopPulse-存在", css["pulse"])
    check("reduced-motion-兜底", css["rm"])

    print("=== pageerror ===")
    check("无 JS 错误", not errs, errs)

    b.close(); srv.shutdown()
print("\n==== 总结：%s ====" % ("全部通过 ✓" if not fails else "失败 %d 项：%s" % (len(fails), fails)))
sys.exit(1 if fails else 0)
