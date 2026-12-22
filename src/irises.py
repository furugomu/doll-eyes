"""虹彩を描く。どれも正面から見た正方形で、外周が虹彩の縁(半径5.9mm)。

    python src/irises.py docs/eyes        目ごとに <id>.jpg(色)、<id>-h.png(凹凸)、<id>-o.png(ガラスの中に浮かぶ層) を書き出す
    関数は (色[リニアRGB], 高さ[0..1], 浮かぶ層[リニアRGBA] or None) を返す。
"""
import sys, os
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from faceup import to_lin, rgb
import xmas

NA, NR = 4096, 512                                    # 極座標の画布: 角度 × 半径
hexlin = lambda h: to_lin(rgb(h))
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

def noise(rng, sa, sr):
    n = gaussian_filter(rng.standard_normal((NA, NR)), (sa, sr), mode=("wrap", "nearest"))
    return n / n.std()

def warp(f, da, dr=0):
    """筋を角度方向(da)と半径方向(dr)にゆらす。単位は極座標の画素。"""
    a, r = np.mgrid[0:NA, 0:NR].astype(float)
    return map_coordinates(f, [a + da, np.clip(r + dr, 0, NR - 1)], order=1, mode="grid-wrap")

def ramp(r, stops):
    x = [s[0] for s in stops]; c = np.array([hexlin(s[1]) for s in stops])
    return np.stack([np.interp(r, x, c[:, k]) for k in range(3)], -1)

def to_disc(f, n):
    y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]
    a, r = (np.arctan2(y, x) / (2 * np.pi) % 1) * NA, np.clip(np.hypot(x, y), 0, 1) * (NR - 1)
    g = lambda q: map_coordinates(q, [a, r], order=1, mode="grid-wrap")
    return g(f) if f.ndim == 2 else np.stack([g(f[..., k]) for k in range(f.shape[2])], -1)

def forest(n=1024):
    """森: 縁は樅の深緑、内へ向かうほど苔色から陽だまりの金茶へ。筋は枝、淡い斑は木漏れ日。"""
    rng = np.random.default_rng(23); r = np.linspace(0, 1, NR)[None]; P = .345
    sway = noise(rng, 90, 70) * 11 + noise(rng, 26, 34) * 3
    fine = warp(noise(rng, 3.0, 60), sway); mid = warp(noise(rng, 9, 85), sway * 1.3)
    twig = np.exp(-(warp(noise(rng, 15, 42), sway * 1.8) / .16) ** 2)              # 枝: 太さのそろわない明るい筋
    twig2 = np.exp(-(warp(noise(rng, 7, 30), sway * 1.5) / .15) ** 2)
    moss = noise(rng, 34, 15) * .6 + noise(rng, 12, 6) * .4                         # 苔むした濃淡
    hollow = st(.9, 2.0, warp(noise(rng, 34, 24), sway)) * st(.44, .56, r) * st(.92, .76, r)   # 枝の間の暗がり
    edge = r + .022 * noise(rng, 45, 200) + .012 * mid                              # 色の境目を波立たせる
    c = ramp(edge, [(0, "6b5230"), (P, "755f36"), (.43, "857743"), (.52, "7c8049"), (.62, "69794a"), (.74, "566c45"), (.86, "40593b"), (1, "25382a")])
    c = c * (1 + .20 * fine + .16 * mid)[..., None]
    k = ((.42 * twig + .26 * twig2) * st(P, .5, r) * st(.99, .8, r))[..., None]
    c = c * (1 - k) + ramp(edge, [(P, "b0985a"), (.52, "aaab70"), (.72, "8a9c66"), (1, "597450")]) * k
    c = c * (1 - .62 * hollow)[..., None] + hexlin("2a4530") * (.35 * hollow)[..., None]
    c = c * (1 + .13 * moss * st(.5, .7, r))[..., None]
    collar = np.exp(-((edge - .475) / .022) ** 2)
    c = c * (1 + .12 * collar)[..., None]
    c = c * (1 - .58 * st(.76, 1.0, edge) ** 1.2)[..., None]
    h = .50 + .10 * fine + .11 * mid + .20 * twig + .10 * twig2 - .34 * hollow + .16 * collar - .18 * st(.86, 1, r)
    h = h * st(P - .02, P + .05, r)
    pup = st(P + .045, P - .02, r + .006 * mid)[..., None]
    c = np.maximum(c, 0) * (1 - pup) + hexlin("12160f") * pup
    col, hgt = to_disc(c, n), np.clip(to_disc(gaussian_filter(h, (1.2, 1.2), mode=("wrap", "nearest")), n), 0, 1)
    # 木漏れ日: 焦点の外れた丸い光をそっと落とす
    y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]; R = np.hypot(x, y); sun = np.zeros((n, n))
    for _ in range(46):
        q, a, s = rng.uniform(.47, .84), rng.uniform(0, 2 * np.pi), rng.uniform(.022, .062)
        d = np.hypot(x - q * np.cos(a), y - q * np.sin(a)) / s
        sun = np.maximum(sun, st(1.25, .55, d) * rng.uniform(.25, 1))
    sun = sun * st(P + .02, P + .12, R) * st(.95, .8, R) * (.55 + .45 * hgt)
    col = col * (1 + .55 * sun)[..., None] + hexlin("e3cf7a") * (.07 * sun)[..., None]
    # ガラスの中に浮かぶ金の粒
    dust = np.zeros((n, n))
    for _ in range(22):
        q, a, s = .84 * np.sqrt(rng.uniform(.38, 1)), rng.uniform(0, 2 * np.pi), rng.uniform(.0035, .009)
        dust = np.maximum(dust, np.exp(-(np.hypot(x - q * np.cos(a), y - q * np.sin(a)) / s) ** 2) * rng.uniform(.25, .65))
    return np.clip(col, 0, 1), hgt, np.dstack([np.broadcast_to(hexlin("f3d68c"), (n, n, 3)), dust])

def plain(n=1024):
    import parts
    c = parts.iris_plain(n); y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]
    g = c.mean(-1); g = g - gaussian_filter(g, n / 60); return c, np.clip(.5 + 1.6 * g, 0, 1) * st(.37, .43, np.hypot(x, y)), None

EYES = {"forest": forest, "plain": plain, **xmas.EYES}

if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    b = lambda a: (np.clip(a, 0, 1) * 255 + .5).astype("u1")
    for k in sys.argv[2:] or EYES:
        f = EYES[k]
        c, h, d = f(1024); Image.fromarray(b(srgb(c))).save(f"{out}/{k}.jpg", quality=93, subsampling=0)
        Image.fromarray(b(h)).save(f"{out}/{k}-h.png")
        if d is None: d = np.zeros((4, 4, 4))
        Image.fromarray(b(np.dstack([srgb(d[..., :3]), d[..., 3]]))).save(f"{out}/{k}-o.png", optimize=True)
        print(k)
