# -*- coding: utf-8 -*-
"""用截图1原图做耳机（100% 一模一样），圆外填珊瑚红，耳罩间叠三本叠放书，输出各尺寸圆角图标。"""
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
from pathlib import Path
import numpy as np

ROOT = Path(r"E:\04 少儿原版课程\06 新概念英语\ily-echo")
SRC = Path(r"C:\Users\Thinkpad\.workbuddy\clipboard-images\clipboard-2026-12-25T03-03-02-027Z-8e69ee35.png")
CORAL = (232, 120, 100)
N = 596
C = 297.5

# 1) 截图1 原图：圆外白底/水印全填珊瑚红（圆内耳机像素完全不动）
im = Image.open(SRC).convert("RGBA")
a = np.array(im).copy()
yy, xx = np.ogrid[:N, :N]
outside = (xx - C) ** 2 + (yy - C) ** 2 > 260 ** 2
# 耳机最低 y=423、耳垫最低 y=402，故 y>460 必为底/水印，全清珊瑚红（去「昵享网/ID」水印残留）
a[outside | (yy > 460)] = (*CORAL, 255)
base = Image.fromarray(a, "RGBA")

# 2) 三本叠放的书（图2形态，书脊朝左 U 形），配色统一到白/深蓝/暖黄；坐标用截图1坐标系 1:1 对齐
# 两耳罩：左 x153..188、右 x407..442，y280..423；中点 x=297.5，中心 y=351.5
# 书与两耳罩水平居中(中心 297.5)且垂直齐平(上下与耳罩 y280..423 对齐)
books = []
ys = [282, 332, 382]
spines = ["#F8C955", "#2E4056", "#F8C955"]
for y, spine in zip(ys, spines):
    x1, x2, h, r = 215.5, 379.5, 40, 19
    books.append(f'''
      <path d="M{x1+r} {y} L{x2} {y} L{x2} {y+h} L{x1+r} {y+h} A{r} {r} 0 0 1 {x1+r} {y} Z"
            fill="#FFFFFF" stroke="#2E4056" stroke-width="5"/>
      <path d="M{x1+r} {y} A{r} {r} 0 0 0 {x1+r} {y+h}" fill="none" stroke="{spine}" stroke-width="9" stroke-linecap="round"/>
      <line x1="{x1+r}" y1="{y+12}" x2="{x2-8}" y2="{y+12}" stroke="#2E4056" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="{x1+r}" y1="{y+28}" x2="{x2-8}" y2="{y+28}" stroke="#2E4056" stroke-width="3.5" stroke-linecap="round"/>
    ''')
book_svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{N}" height="{N}" viewBox="0 0 {N} {N}">{"".join(books)}</svg>'

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    p = b.new_page(viewport={"width": N, "height": N})
    p.set_content(f'<html><body style="margin:0;overflow:hidden">{book_svg}</body></html>')
    p.screenshot(path=str(ROOT / "_icon_books.png"), omit_background=True)
    b.close()

book_img = Image.open(ROOT / "_icon_books.png").convert("RGBA")
base.alpha_composite(book_img)
base.save(ROOT / "_icon_composite.png")

# 3) 缩放 + 圆角裁切（圆角半径按 112/512 比例）
sizes = {"icon-512.png": 512, "icon-192.png": 192, "icon-128.png": 128,
         "apple-touch-icon.png": 180, "favicon.png": 64}
for name, s in sizes.items():
    scaled = base.resize((s, s), Image.LANCZOS)
    mask = Image.new("L", (s, s), 0)
    rad = round(112 * s / 512)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius=rad, fill=255)
    scaled.putalpha(mask)
    scaled.save(ROOT / name)
    print(name, s)
