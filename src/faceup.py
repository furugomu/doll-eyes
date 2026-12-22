"""お化粧(フェイスアップ)のテクスチャを描く。正面からの投影で貼る。

    python src/faceup.py out.png
    UV: u = (x + 36) / 72,  v = (y + 40) / 96
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.interpolate import CubicSpline
import spec as S
from sculpt import poly_sdf, line_dist, step, gauss

X0, X1, Y0, Y1 = -36.0, 36.0, -40.0, 56.0
SKIN = np.array([246, 216, 199]) / 255.0           # 素体の色。頂点側・背面の色もこれ

def to_lin(c): c = np.asarray(c, float); return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def rgb(h): return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)]) / 255.0

def paint(ppm=28):
    """右半分を描いて鏡写しにする。ppm = 1mm あたりの画素数。毛の一本ずつだけは左右別に植える。"""
    W, H = int(36 * ppm), int(96 * ppm)
    x = (np.arange(W) + .5) / ppm; y = Y1 - (np.arange(H) + .5) / ppm
    X, Y = np.meshgrid(x, y); ex = X - S.EYE_X
    img = np.ones((H, W, 3)) * SKIN
    def glaze(color, a):                            # 薄い絵の具を重ねる(乗算寄り)
        nonlocal img
        a = np.clip(a, 0, 1)[..., None]; c = rgb(color)
        img = img * (1 - a) + (img * c * .55 + c * .45) * a
    rng = np.random.default_rng(3)
    from scipy.ndimage import gaussian_filter
    mott = gaussian_filter(rng.standard_normal((H, W), dtype='f4')[::8, ::8], 5); mott /= mott.std()
    mott = np.asarray(Image.fromarray(mott).resize((W, H), Image.BICUBIC))
    # 血色
    glaze("f0a49a", (.44 + .02 * mott) * gauss(X, Y, 19.0, -11.5, 6.0, 4.6, -.3) * step(26.8, 19.5, X))
    glaze("ef9f94", .30 * gauss(X, Y, 0, -13.2, 3.0, 2.0))
    glaze("ef9f94", .26 * gauss(X, Y, 0, -31.5, 4.5, 2.2))
    glaze("e9a596", .16 * gauss(X, Y, 0, -17.6, 1.2, 1.6))
    # 目元
    q = np.s_[int((Y1 - 14) * ppm):int((Y1 + 11) * ppm), int(4 * ppm):int(29 * ppm)]
    op = np.full(X.shape, 9.0); op[q] = poly_sdf(ex[q], Y[q], S.lid_outline())
    cr = np.full(X.shape, 9.0); ct = np.zeros(X.shape); cr[q], ct[q] = line_dist(ex[q], Y[q], S.curve(S.CREASE))
    up = np.full(X.shape, 9.0); ut = np.zeros(X.shape); up[q], ut[q] = line_dist(ex[q], Y[q], S.curve(S.LID_UPPER))
    lo = np.full(X.shape, 9.0); lt = np.zeros(X.shape); lo[q], lt[q] = line_dist(ex[q], Y[q], S.curve(S.LID_LOWER))
    above = step(-2.2, .5, Y - np.interp(ex, *np.array(S.LID_UPPER).T))
    glaze("d9877c", .34 * np.exp(-(np.clip(op, 0, 99) / 2.6) ** 2) * (.55 + .45 * step(-4, 8, ex)))
    glaze("b8695f", .42 * np.exp(-(cr / .38) ** 2) * np.sin(np.pi * np.clip(ct, .02, .98)) ** .5)
    glaze("c98075", .22 * np.exp(-(cr / 1.3) ** 2) * step(0, .7, ct))
    glaze("e8ac9e", .35 * step(.35, -.1, op))                           # まぶたの厚みの断面
    glaze("4a2f2a", .88 * np.exp(-(np.clip(up - .10, 0, 9) / (.20 + .22 * ut)) ** 2) * above * step(0, .12, ut))
    glaze("8c5a50", .45 * np.exp(-(lo / .26) ** 2) * step(.25, .9, lt))
    # 唇
    ax = np.clip(X, 0, S.MOUTH_W)
    cs = lambda c: CubicSpline(*np.array(c, float).T, bc_type=((1, 0.0), (2, 0.0)))(ax)
    ym, yt, yb = cs(S.MOUTH_LINE), cs(S.LIP_TOP), cs(S.LIP_BOTTOM)
    t = np.where(Y > ym, (Y - ym) / np.maximum(yt - ym, .08), (ym - Y) / np.maximum(ym - yb, .08))
    ins = step(S.MOUTH_W + .1, S.MOUTH_W - 1.0, X)
    lines = .5 + .5 * np.sin(X * 9 + 1.5 * np.sin(X * 3.1) + 1.2 * np.sin(Y * 1.7))
    glaze("dd7f7a", ins * (.78 * step(1.12, .55, t)) * (.88 + .12 * lines))
    glaze("b5484e", ins * .60 * step(.75, 0, t))
    glaze("7c2f35", .75 * np.exp(-((Y - ym) / .17) ** 2) * step(S.MOUTH_W + .3, S.MOUTH_W - .8, X))
    img = np.concatenate([img[:, ::-1], img], 1)

    # 毛: 眉と、描きまつげ(下)。2倍で描いて縮める
    K = 2; hair = Image.new("L", (2 * W * K, H * K), 0); dr = ImageDraw.Draw(hair)
    px = lambda p: ((p[..., 0] - X0) * ppm * K, (Y1 - p[..., 1]) * ppm * K)
    def stroke(p0, d, bend, L, w, a):
        s = np.linspace(0, 1, 12)[:, None]; n = np.array([-d[1], d[0]])
        p = p0 + d * L * s + n * bend * L * s ** 2
        xx, yy = px(p)
        for i in range(11):
            ww = w * ppm * K * (1 - .85 * (i / 11) ** 1.5)
            dr.line([xx[i], yy[i], xx[i+1], yy[i+1]], fill=int(a * 255), width=max(1, round(ww)))
    BROW = S.curve([(6.8, 10.0), (11.5, 11.6), (17.0, 12.3), (21.5, 11.5), (25.2, 9.4)], 400)
    lowc = S.curve(S.LID_LOWER, 400)
    for side in (-1, 1):
        rng = np.random.default_rng(10 + side)
        m = np.array([side, 1.0])
        for i in range(420):
            u = rng.random() ** .9; k = int(u * 398); p = BROW[k]; tg = BROW[k+1] - p; tg /= np.linalg.norm(tg)
            half = np.interp(u, [0, .12, .45, 1], [.35, .65, .55, .08]); off = rng.uniform(-1, 1)
            nrm = np.array([-tg[1], tg[0]])
            ang = np.interp(u, [0, .25, .7, 1], [1.05, .55, .2, .02]) * (1 if off < .3 else -.1) + rng.normal(0, .09)
            d = tg * np.cos(ang) + nrm * np.sin(ang)
            stroke((p + nrm * off * half) * m, d * m, -.12 * side, np.interp(u, [0, .3, 1], [1.2, 1.9, 1.5]) * rng.uniform(.8, 1.15),
                   .10, np.interp(u, [0, .15, .8, 1], [.25, .6, .66, .42]) * rng.uniform(.7, 1.2))
        for u in np.linspace(.36, .97, 21):
            k = int(u * 398); p = lowc[k] + [S.EYE_X, -.12]; tg = lowc[k+1] - lowc[k]; tg /= np.linalg.norm(tg)
            d = np.array([tg[1], -tg[0]]) + tg * np.interp(u, [.3, 1], [-.1, .95]) + rng.normal(0, .06, 2); d /= np.linalg.norm(d)
            stroke(p * m, d * m, .22 * side, np.interp(u, [.3, .8, 1], [.7, 1.5, 1.3]) * rng.uniform(.8, 1.15), .10, .55)
    a = np.asarray(hair.resize((2 * W, H), Image.LANCZOS)) / 255.0
    soft = np.asarray(hair.resize((2 * W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.55 * ppm))) / 255.0
    c = rgb("6b4a3e")
    for al in (soft * .8, a): img = img * (1 - al[..., None]) + c * al[..., None]
    return img

if __name__ == "__main__":
    im = paint()
    Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype("u1")).save(sys.argv[1]); print(im.shape)
