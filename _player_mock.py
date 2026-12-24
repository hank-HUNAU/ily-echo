# -*- coding: utf-8 -*-
"""纯音频播放器改造前预览 mock：列表页 + 播放页（汽水音乐风格 + 现有品牌绿）。"""
import http.server, socketserver, threading, json
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
OUT = ROOT / "_p1_shots"
OUT.mkdir(exist_ok=True)

# 真实课数据：前 8 课标题
lessons = []
for n in range(1, 9):
    d = json.loads((ROOT / "data" / f"L{n:02d}.json").read_text(encoding="utf-8"))
    mm, ss = divmod(int(d["duration"]), 60)
    lessons.append({"no": n, "en": d["title"], "zh": d["titleZh"], "dur": f"{mm}:{ss:02d}"})

# 播放页歌词：L01 正文前 5 句
d1 = json.loads((ROOT / "data" / "L01.json").read_text(encoding="utf-8"))
lyr = [(s["en"], s["zh"]) for s in d1["sentences"][1:6]]

FAV = {2, 5}   # 示例收藏

cards = "\n".join(
    f'''<div class="card{' fav' if l['no'] in FAV else ''}">
      <div class="cv"><span>{l['no']:02d}</span></div>
      <div class="meta"><b>{l['en']}</b><div>{l['zh']} · {l['dur']}</div></div>
      <div class="star{' on' if l['no'] in FAV else ''}">{'★' if l['no'] in FAV else '☆'}</div>
    </div>''' for l in lessons)

lyr_html = "\n".join(
    f'<div class="line{" now" if i == 1 else ""}"><p>{en}</p><span>{zh}</span></div>'
    for i, (en, zh) in enumerate(lyr))

HTML = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box;font-family:'Noto Sans SC',sans-serif}}
body{{background:#DDE1E6;display:flex;gap:40px;padding:30px;justify-content:center}}
.phone{{width:412px;height:892px;background:#F5F7F9;border-radius:28px;overflow:hidden;
  box-shadow:0 12px 40px rgba(0,0,0,.18);display:flex;flex-direction:column;position:relative;flex:0 0 auto}}
.label{{position:absolute;top:6px;left:50%;transform:translateX(-50%);font-size:12px;color:#667}}
/* ---- 列表页 ---- */
.home .top{{padding:26px 20px 10px;display:flex;align-items:center;justify-content:space-between}}
.home .top h1{{font-size:24px;color:#1B2733;font-weight:600;letter-spacing:.5px}}
.home .top h1 em{{font-style:normal;color:#0B8A5F}}
.home .top .ic{{width:38px;height:38px;border-radius:12px;background:#E7EBEF;display:flex;
  align-items:center;justify-content:center;color:#5F6B77;font-size:17px}}
.tabs{{display:flex;gap:8px;padding:8px 20px 12px}}
.tabs span{{padding:7px 18px;border-radius:999px;background:#E7EBEF;color:#5F6B77;font-size:14px}}
.tabs span.on{{background:#0B8A5F;color:#fff;font-weight:500}}
.cards{{flex:1;overflow:hidden;padding:0 14px}}
.card{{display:flex;align-items:center;gap:12px;background:#fff;border-radius:16px;
  padding:12px 14px;margin-bottom:9px}}
.cv{{width:52px;height:52px;border-radius:12px;background:linear-gradient(135deg,#0B8A5F,#12B27B);
  color:#fff;display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:600;flex:0 0 auto}}
.card:nth-child(2n) .cv{{background:linear-gradient(135deg,#3C6CA8,#5E93CB)}}
.card:nth-child(3n) .cv{{background:linear-gradient(135deg,#B5752B,#D99A45)}}
.meta{{flex:1;min-width:0}} .meta b{{font-size:15px;color:#1B2733;display:block;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.meta div{{font-size:12px;color:#8A94A0;margin-top:3px}}
.star{{font-size:20px;color:#C6CDD4}} .star.on{{color:#F5B83D}}
.mini{{margin:0 14px 14px;background:#1B2733;border-radius:16px;padding:10px 14px;
  display:flex;align-items:center;gap:12px}}
.mini .mcv{{width:40px;height:40px;border-radius:10px;background:linear-gradient(135deg,#0B8A5F,#12B27B);
  display:flex;align-items:center;justify-content:center;color:#fff;font-size:13px;font-weight:600}}
.mini .mm{{flex:1;min-width:0}} .mini .mm b{{color:#fff;font-size:13px;display:block}}
.mini .mm span{{color:#9AA6B2;font-size:11px}}
.mini .mbtn{{display:flex;gap:14px;color:#fff;font-size:16px;align-items:center}}
/* ---- 播放页 ---- */
.play .ptop{{padding:26px 20px 6px;display:flex;align-items:center;justify-content:space-between}}
.play .ptop .ic{{width:36px;height:36px;border-radius:50%;background:#E7EBEF;display:flex;
  align-items:center;justify-content:center;color:#5F6B77;font-size:15px}}
.play .ptop .ic.heart{{color:#F5B83D;background:#FBF3E3}}
.ptitle{{text-align:center;margin-top:4px}} .ptitle b{{font-size:18px;color:#1B2733}}
.ptitle span{{display:block;font-size:12px;color:#8A94A0;margin-top:3px}}
.cover{{width:250px;height:250px;margin:18px auto 0;border-radius:24px;
  background:linear-gradient(135deg,#0B8A5F 0%,#0E6E52 60%,#0A4A38 100%);
  display:flex;align-items:center;justify-content:center;position:relative;
  box-shadow:0 16px 34px rgba(11,138,95,.28)}}
.cover::before{{content:'';position:absolute;inset:70px;border-radius:50%;
  background:#0A3A2C;box-shadow:0 0 0 10px rgba(255,255,255,.08)}}
.cover span{{font-size:44px;color:rgba(255,255,255,.9);font-weight:600;z-index:1}}
.hint{{text-align:center;font-size:11px;color:#9AA6B2;margin-top:10px}}
.lyr{{flex:1;margin:14px 24px 0;overflow:hidden;position:relative}}
.lyr .line{{margin-bottom:14px}} .lyr p{{font-size:14px;color:#B7BFC8;line-height:1.45}}
.lyr .line span{{font-size:11px;color:#C9CFD6;display:block;margin-top:2px}}
.lyr .line.now p{{font-size:19px;color:#0B8A5F;font-weight:600}}
.lyr .line.now span{{color:#7A8591;font-size:12px}}
.pbar{{padding:0 26px;display:flex;align-items:center;gap:10px;font-size:11px;color:#8A94A0}}
.pbar .track{{flex:1;height:4px;border-radius:2px;background:#DDE3E8;position:relative}}
.pbar .track i{{position:absolute;left:0;top:0;bottom:0;width:34%;background:#0B8A5F;border-radius:2px}}
.pbar .track b{{position:absolute;left:34%;top:50%;transform:translate(-50%,-50%);
  width:13px;height:13px;border-radius:50%;background:#0B8A5F}}
.pctl{{display:flex;align-items:center;justify-content:center;gap:34px;padding:20px 0 12px}}
.pctl .s{{width:44px;height:44px;border-radius:50%;background:#E7EBEF;color:#33414E;
  display:flex;align-items:center;justify-content:center;font-size:15px}}
.pctl .m{{width:66px;height:66px;border-radius:50%;background:#0B8A5F;color:#fff;
  display:flex;align-items:center;justify-content:center;font-size:24px;
  box-shadow:0 10px 24px rgba(11,138,95,.35)}}
.looprow{{display:flex;justify-content:center;padding-bottom:22px}}
.looprow span{{font-size:12px;color:#5F6B77;background:#E7EBEF;border-radius:999px;padding:6px 16px}}
.looprow span.on{{background:#0B8A5F;color:#fff}}
</style></head><body>

<div class="phone home"><div class="label">屏1 · 列表页（首页）</div>
  <div class="top"><h1>ily <em>Echo</em></h1><div class="ic">⌕</div></div>
  <div class="tabs"><span class="on">全部 96</span><span>收藏 ★</span></div>
  <div class="cards">{cards}
    <div class="card"><div class="cv"><span>09</span></div><div class="meta"><b>Not a musical</b><div>并非音乐 · 1:12</div></div><div class="star">☆</div></div>
  </div>
  <div class="mini"><div class="mcv"><span>01</span></div>
    <div class="mm"><b>A Private Conversation</b><span>新概念英语 2 · 播放中</span></div>
    <div class="mbtn"><span>◀|</span><span>❚❚</span><span>|▶</span></div></div>
</div>

<div class="phone play"><div class="label">屏2 · 播放页（封面 ↔ 歌词 左右滑）</div>
  <div class="ptop"><div class="ic">‹</div><div class="ic heart">♥</div></div>
  <div class="ptitle"><b>A Private Conversation</b><span>私人谈话 · L01 · 新概念英语 2</span></div>
  <div class="cover"><span>01</span></div>
  <div class="hint">← 封面 · 歌词 → ｜ 上下滑切课</div>
  <div class="lyr">{lyr_html}</div>
  <div class="pbar"><span>0:26</span><div class="track"><i></i><b></b></div><span>1:16</span></div>
  <div class="pctl"><div class="s">◀|</div><div class="m">❚❚</div><div class="s">|▶</div></div>
  <div class="looprow"><span class="on">单句循环 开</span><span>字幕 中英</span></div>
</div>

</body></html>'''

mock_path = OUT / "player_redesign_mock.html"
mock_path.write_text(HTML, encoding="utf-8")
print("mock:", mock_path)

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    p = b.new_page(viewport={"width": 920, "height": 960})
    p.goto(mock_path.as_uri())
    p.wait_for_timeout(600)
    p.screenshot(path=str(OUT / "player_redesign_预览.png"), full_page=True)
    print("shot:", OUT / "player_redesign_预览.png")
    b.close()
