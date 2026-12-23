"""形の修正前後を一枚に並べる。
    python src/compare.py 前.npz 後.npz 前の画像フォルダ 後の画像フォルダ 出力フォルダ
    画像は render.py の cmp-front, cmp-45, cmp-side, cmp-mouth, 任意で cmp-lips, cmp-lips45(同じ照明・同じカメラ)。
"""
import sys, os, numpy as np
from PIL import Image, ImageDraw, ImageFont
from silhouette import midline
a, b, da, db, out = sys.argv[1:6]; os.makedirs(out, exist_ok=True)
FONT = "/usr/share/fonts/truetype/fonts-japanese-gothic.ttf"; font = lambda s: ImageFont.truetype(FONT, s)
im = lambda d, n: Image.open(f"{d}/cmp-{n}.png").convert("RGB")
INK, BG, OLD, NEW = "#fbf1ec", "#2f2625", "#ffd23f", "#e0303a"
W, H = im(da, "front").size; m, top = 110, 70
s = Image.new("RGB", (m + 3 * W, top + 2 * H + 8), BG); d = ImageDraw.Draw(s)
for i, (n, t) in enumerate((("front", "正面"), ("45", "斜め45度"), ("side", "真横"))):
    d.text((m + W * i + W / 2, top / 2), t, INK, font(36), "mm")
    for j, k in enumerate((da, db)): s.paste(im(k, n), (m + W * i, top + j * (H + 8)))
for j, t in enumerate(("修正前", "修正後")):
    for q, c in enumerate(t): d.text((m / 2, top + j * (H + 8) + H / 2 + (q - 1) * 46), c, INK, font(38), "mm")
s.save(f"{out}/sheet.png")
# 口もとの拡大
if os.path.exists(f"{db}/cmp-lips.png"):
    w, h = im(db, "lips").size; s = Image.new("RGB", (m + 3 * w, top + 2 * h + 8), BG); d = ImageDraw.Draw(s)
    for i, (n, t) in enumerate((("lips", "正面"), ("lips45", "斜め45度"), ("mouth", "真横"))):
        d.text((m + w * i + w / 2, top / 2), t, INK, font(36), "mm")
        for j, k in enumerate((da, db)): s.paste(im(k, n), (m + w * i, top + j * (h + 8)))
    for j, t in enumerate(("修正前", "修正後")):
        for q, c in enumerate(t): d.text((m / 2, top + j * (h + 8) + h / 2 + (q - 1) * 46), c, INK, font(38), "mm")
    s.save(f"{out}/lips.png")
# 横顔の拡大。実測した正中の線を重ねる(cmp-mouth は中心 z=30, y=-20、距離95)
ys = np.arange(-34.2, -9, .1); K = W / (95 * .36); P = [midline(f, 0.0, ys)[1] for f in (a, b)]
xy = lambda z: [(W / 2 - (q - 30) * K, H / 2 - (y + 20) * K) for y, q in zip(ys, z)]
s = Image.new("RGB", (3 * W + 16, top + H), BG); d = ImageDraw.Draw(s)
for i, (k, t) in enumerate(((da, "修正前"), (db, "修正後"), (db, "修正後に、前の線(黄)と後の線(赤)を重ねたもの"))):
    s.paste(im(k, "mouth"), (i * (W + 8), top)); d.text((i * (W + 8) + W / 2, top / 2), t, INK, font(34), "mm")
o = 2 * (W + 8)
for z, c in ((P[0], OLD), (P[1], NEW)): d.line([(x + o, y + top) for x, y in xy(z)], c, 4, joint="curve")
s.save(f"{out}/profile.png")
