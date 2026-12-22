"""模様の入った目: クリスマスの三種。

下へ向かって明るむ地色を虹彩に描き、白い線画はガラスの中に浮かぶ別の層に描く。
座標は虹彩の半径を1とし、x=右、y=上。まぶたに隠れるので絵柄は |y| < 0.7 に収める。
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from faceup import to_lin, rgb

hexlin = lambda h: to_lin(rgb(h))
st = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
TAU = 2 * np.pi

# ---- 線画の道具 ---------------------------------------------------------
class Ink:
    """白や金の線を重ねる透明な層。4倍で描いて縮める。"""
    def __init__(s, n, k=4):
        s.n, s.k, s.N = n, k, n * k; s.rgb = np.ones((n, n, 3)); s.a = np.zeros((n, n)); s.batch = {}
    def _d(s, col, al):
        key = (col, al)
        if key not in s.batch: im = Image.new("L", (s.N, s.N), 0); s.batch[key] = (im, ImageDraw.Draw(im))
        return s.batch[key][1]
    def px(s, p): p = np.asarray(p, float); return np.c_[(p[:, 0] + 1) / 2 * s.N, (1 - p[:, 1]) / 2 * s.N]
    def line(s, p, w=.018, col="ffffff", al=1., taper=False):
        d = s._d(col, al); q = s.px(p); m = len(q)
        ws = w * s.N / 2 * (np.sin(np.linspace(.12, 1, m) * np.pi * .93) ** .6 if taper else np.ones(m))
        for i in range(m - 1): d.line([*q[i], *q[i + 1]], fill=255, width=max(1, round(ws[i])))
        for c, r in zip(q, ws / 2): d.ellipse([*(c - r), *(c + r)], fill=255)
    def fill(s, p, col="ffffff", al=1.): s._d(col, al).polygon([tuple(q) for q in s.px(p)], fill=255)
    def cut(s, p, col="ffffff", al=1., w=None):
        d = s._d(col, al); q = [tuple(z) for z in s.px(p)]
        d.polygon(q, fill=0) if w is None else d.line(q, fill=0, width=round(w * s.N / 2), joint="curve")
    def dot(s, x, y, r, col="ffffff", al=1.): s.fill(circ(x, y, r), col, al)
    def flush(s):
        for (col, al), (im, _) in s.batch.items():
            m = np.asarray(im.resize((s.n, s.n), Image.LANCZOS)) / 255. * al; c = hexlin(col)
            na = m + s.a * (1 - m); k = np.where(na > 1e-4, m / np.maximum(na, 1e-4), 0)[..., None]
            s.rgb = s.rgb * (1 - k) + c * k; s.a = na
        s.batch = {}
    def glow(s, sig=.02, amt=.5, col=None):
        """線のまわりににじむ光。"""
        s.flush(); g = np.clip(gaussian_filter(s.a, sig * s.n / 2) * amt, 0, 1)
        gc = np.stack([gaussian_filter(s.rgb[..., i] * s.a, sig * s.n / 2) for i in range(3)], -1) / np.maximum(gaussian_filter(s.a, sig * s.n / 2), 1e-4)[..., None]
        if col: gc = gc * .3 + hexlin(col) * .7
        na = s.a + g * (1 - s.a); k = (s.a / np.maximum(na, 1e-4))[..., None]; s.rgb = s.rgb * k + gc * (1 - k); s.a = na
    def out(s): s.flush(); return np.dstack([np.clip(s.rgb, 0, 1), s.a])

def circ(x, y, r, m=48, ry=None): a = np.linspace(0, TAU, m); return np.c_[x + r * np.cos(a), y + (ry or r) * np.sin(a)]
def tf(p, x=0, y=0, s=1, rot=0):
    c, q = np.cos(rot), np.sin(rot); p = np.asarray(p, float) * s; return p @ np.array([[c, q], [-q, c]]) + [x, y]
def bez(*P, m=24):
    """3次ベジエを連ねる: 始点, (制御,制御,終点)..."""
    P = np.asarray(P, float); t = np.linspace(0, 1, m)[:, None]; out = [P[:1]]
    for i in range(0, len(P) - 1, 3):
        a, b, c, d = P[i:i + 4]; out.append(((1-t)**3*a + 3*(1-t)**2*t*b + 3*(1-t)*t*t*c + t**3*d)[1:])
    return np.concatenate(out)
mir = lambda p: np.asarray(p) * [-1, 1]

# ---- 図案 ---------------------------------------------------------------
def star(k, x, y, r, n=5, inner=.42, rot=0, col="ffffff", al=1., solid=True, w=.014):
    a = np.linspace(0, TAU, 2 * n + 1) + np.pi / 2 + rot; rr = np.where(np.arange(2 * n + 1) % 2, r * inner, r)
    p = np.c_[x + rr * np.cos(a), y + rr * np.sin(a)]; k.fill(p, col, al) if solid else k.line(p, w, col, al)

def twinkle(k, x, y, r, col="ffffff", al=1.):
    t = np.linspace(0, TAU, 161); c, s = np.cos(t), np.sin(t)      # 四方へ伸びるきらめき
    k.fill(np.c_[x + r * .62 * np.sign(c) * np.abs(c) ** 3.6, y + r * np.sign(s) * np.abs(s) ** 3.6], col, al)

def snowflake(k, x, y, r, kind=0, rot=0, w=.016, col="ffffff", al=1.):
    for i in range(6):
        T = lambda p: tf(p, x, y, r, rot + i * TAU / 6)
        k.line(T([(0, .0), (0, 1)]), w, col, al)
        for h, l in {0: [(.36, .26), (.60, .30), (.82, .15)], 1: [(.48, .36), (.76, .20)], 2: [(.62, .32)]}[kind]:
            k.line(T([(-l * .87, h + l * .5), (0, h), (l * .87, h + l * .5)]), w * .85, col, al)
        if kind == 0: k.line(T([(0, .20), (-.13, .30), (0, .40)] ), w * .7, col, al)
        if kind == 2: k.dot(*T([(0, 1.0)])[0], r * .10, col, al)
    if kind != 2: k.line(np.array([(x + r * .2 * np.cos(a + rot), y + r * .2 * np.sin(a + rot)) for a in np.linspace(0, TAU, 7) + np.pi / 6]), w * .8, col, al)

def fir(k, x, y, h, w=.013, tiers=3, solid=False, col="ffffff", al=1.):
    R = []
    for i in range(tiers):
        t0, t1 = i / tiers, (i + 1) / tiers; b = .16 + .24 * t1; top = .10 + .16 * t0
        R += [(top * .55, 1 - t0 * .86), (b, 1 - t1 * .86)] if i else [(0, 1), (b, 1 - t1 * .86)]
    p = np.array(R + [(-a, b) for a, b in R[::-1]] ); p = tf(p, x, y, h)
    k.fill(p, col, al) if solid else k.line(np.r_[p, p[:1]], w, col, al)
    k.line(tf([(0, .13), (0, 0)], x, y, h), w * 1.6, col, al)

def bow(k, x, y, s, rot=0, w=.016, solid=False, col="ffffff", al=1.):
    loop = bez((.06, .05), (.30, .46), (.92, .52), (.86, .06), (.84, -.30), (.34, -.26), (.06, -.05))
    tail = bez((.05, -.08), (.16, -.34), (.30, -.56), (.52, -.78), (.40, -.76), (.36, -.78), (.30, -.90), (.16, -.66), (.02, -.40), (-.02, -.10))
    for m in (lambda p: p, mir):
        for q in (loop, tail): (k.fill if solid else lambda p, c, a: k.line(p, w, c, a))(tf(m(q), x, y, s, rot), col, al)
        c = bez((.14, .02), (.30, .12), (.44, .14), (.58, .10)); q = tf(m(c), x, y, s, rot)
        k.cut(q, col, al, w * .8) if solid else k.line(q, w * .7, col, al)
    k.fill(tf(circ(0, 0, .125), x, y, s, rot), col, al)

def bell(k, x, y, s, rot=0, w=.017, col="ffffff", al=1.):
    half = bez((0, .62), (.22, .62), (.32, .46), (.34, .20), (.36, -.06), (.42, -.22), (.58, -.36))
    T = lambda p: tf(p, x, y, s, rot)
    k.line(T(np.r_[mir(half)[::-1], half[1:]]), w, col, al)
    k.line(T(bez((-.58, -.36), (-.3, -.50), (.3, -.50), (.58, -.36))), w, col, al); k.line(T(bez((-.58, -.36), (-.3, -.24), (.3, -.24), (.58, -.36))), w * .7, col, al)
    k.fill(T(circ(0, -.56, .12)), col, al); k.line(T(circ(0, .70, .085)), w * .8, col, al)
    k.line(T(bez((-.17, .36), (-.21, .20), (-.22, .05), (-.26, -.08))), w * .9, col, al)
    k.line(T(bez((-.395, -.12), (-.2, -.02), (.2, -.02), (.395, -.12))), w * .6, col, al)

def holly(k, x, y, s, rot=0, w=.014, col="ffffff", al=1.):
    spine = [(0, 0)]; R = [(0, 0)]
    pts = [(.0, .0), (.22, .16), (.20, .34), (.32, .52), (.22, .68), (.18, .86), (0, 1.12)]
    side = np.concatenate([bez(a, (a[0] * .55 + b[0] * .30, a[1] * .7 + b[1] * .3), (a[0] * .30 + b[0] * .50, a[1] * .3 + b[1] * .7), b, m=8)[(i > 0):] for i, (a, b) in enumerate(zip(pts, pts[1:]))])
    T = lambda p: tf(p, x, y, s, rot); k.line(T(np.r_[side, mir(side)[::-1][1:]]), w, col, al); k.line(T([(0, .06), (0, .92)]), w * .7, col, al)
    for h in (.30, .52, .72):
        for m in (1, -1): k.line(T([(0, h - .06), (m * .13, h + .06)]), w * .55, col, al)

def cane(k, x, y, s, rot=0, col="ffffff", al=1.):
    c = np.r_[[(0, -1)], bez((0, 0), (0, .48), (.56, .48), (.56, .02), m=30)]; c = np.r_[np.c_[np.zeros(20), np.linspace(-1, 0, 20)], c[2:]]
    q = tf(c, x, y, s, rot); g = np.gradient(q, axis=0); g /= np.linalg.norm(g, axis=1)[:, None]; nr = np.c_[-g[:, 1], g[:, 0]]; h = .105 * s
    k.line(np.r_[q + nr * h, (q - nr * h)[::-1], (q + nr * h)[:1]], .012, col, al)
    for i in range(2, len(q) - 3, 6): k.fill([q[i] + nr[i] * h, q[i + 2] + nr[i + 2] * h, q[i + 3] - nr[i + 3] * h, q[i + 1] - nr[i + 1] * h], col, al)

def bauble(k, x, y, r, col="ffffff", w=.014, style=0):
    k.line(circ(x, y, r), w, "ffffff"); k.fill([(x - r * .22, y + r * .96), (x + r * .22, y + r * .96), (x + r * .22, y + r * 1.24), (x - r * .22, y + r * 1.24)])
    k.line(circ(x, y + r * 1.42, r * .16, 20), w * .6)
    if style == 0: k.line(np.c_[np.linspace(-.92, .92, 13) * r + x, y + r * .16 * np.where(np.arange(13) % 2, 1, -1)], w * .8, col); 
    elif style == 1: star(k, x, y, r * .55, col=col)
    else:
        for h in (-.3, .3): k.line(bez((x - r * .93, y + h * r), (x - r * .4, y + (h - .2) * r), (x + r * .4, y + (h - .2) * r), (x + r * .93, y + h * r)), w * .8, col)

def gift(k, x, y, s, w=.013):
    k.line([(x - s, y), (x + s, y), (x + s, y + s * 1.3), (x - s, y + s * 1.3), (x - s, y)], w); k.line([(x, y), (x, y + s * 1.3)], w * 1.6, "ffe2a0"); k.line([(x - s, y + s * .7), (x + s, y + s * .7)], w * 1.3, "ffe2a0")
    for m in (1, -1): k.line(bez((x, y + s * 1.3), (x + m * s * .3, y + s * 2.), (x + m * s, y + s * 1.9), (x, y + s * 1.3)), w, "ffe2a0")

def scatter(k, rng, n, r0, r1, size, avoid=(), col=("ffffff",), ymax=.72):
    for _ in range(n):
        for _ in range(60):
            r, a = np.sqrt(rng.uniform(r0**2, r1**2)), rng.uniform(0, TAU); x, y = r * np.cos(a), r * np.sin(a)
            if abs(y) < ymax and all(np.hypot(x - u, y - v) > q for u, v, q in avoid): break
        k.dot(x, y, rng.uniform(*size), col[rng.integers(len(col))], round(rng.uniform(.5, 1), 1))

# ---- 地色 ---------------------------------------------------------------
def ground(n, stops, pupil, glow, seed, rim):
    """上が暗く下が明るい地。瞳は輪郭をぼかした縦長、下半分に光の花弁。"""
    y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]; r, a = np.hypot(x, y), np.arctan2(y + .02, x); rng = np.random.default_rng(seed)
    v = y + .10 * (x * x - .3)
    s = [q[0] for q in stops]; C = np.array([hexlin(q[1]) for q in stops]); c = np.stack([np.interp(v, s, C[:, i]) for i in range(3)], -1)
    c = np.stack([gaussian_filter(c[..., i], n * .02) for i in range(3)], -1)
    low = st(.15, -.55, y)
    ray = sum(rng.normal() * np.cos(m * a + rng.uniform(0, TAU)) for m in (17, 23, 31, 41, 53)) / 2.2
    c = c * (1 + .16 * ray * st(.3, .6, r) * (.35 + .65 * low))[..., None]
    pet = np.abs(np.cos(a * 9)) ** 1.6 * st(.42, .62, r) * st(.93, .80, r) * low      # 花弁
    c = c + hexlin(glow) * (.17 * pet)[..., None]
    c = c + hexlin(glow) * (.16 * np.exp(-((x / .55) ** 2 + ((y + .74) / .30) ** 2)))[..., None]
    for _ in range(20):
        q, t, z = rng.uniform(.35, .85), rng.uniform(-np.pi, 0), rng.uniform(.025, .075)
        c = c + hexlin(glow) * (.13 * rng.random() * st(1.1, .8, np.hypot(x - q * np.cos(t), y - q * np.sin(t)) / z))[..., None]
    p = st(1.22, .72, np.hypot(x / .30, (y - .03) / .37))[..., None]; c = c * (1 - .93 * p) + hexlin(pupil) * .93 * p
    e = st(.83, .99, r)[..., None]; c = c * (1 - .88 * e) + hexlin(rim) * .88 * e
    c = c + hexlin(glow) * (.30 * np.exp(-((r - .855) / .022) ** 2) * st(-.2, -.7, y))[..., None]     # 縁の照り返し
    h = .6 + .12 * gaussian_filter(ray, n * .002) * st(.35, .6, r) + .10 * pet - .25 * p[..., 0]
    return np.clip(c, 0, 1), np.clip(h, 0, 1)

# ---- 三つの目 -------------------------------------------------------------
def holynight(n=1024):
    """聖夜: 真夜中の藍から雪明かりへ。雪の結晶と三日月、雪の丘の小さな村。"""
    col, h = ground(n, [(-.95, "c2defa"), (-.72, "76aee6"), (-.44, "3a77cc"), (.0, "214ca4"), (.38, "142a6b"), (.9, "080f30")], "070c28", "d9ecff", 3, "0a1540")
    k = Ink(n); rng = np.random.default_rng(12)
    snowflake(k, -.20, .13, .27, 0, .12, .018); snowflake(k, .30, -.08, .135, 1, .3, .013); snowflake(k, -.60, -.10, .10, 2, 0, .011)
    snowflake(k, .10, .55, .085, 1, .2, .010); snowflake(k, .66, .02, .075, 2, .2, .009); snowflake(k, -.50, .46, .085, 1, .5, .010)
    a = np.linspace(-2.2, 1.35, 60); o = np.c_[np.cos(a), np.sin(a)]; b = np.linspace(1.62, -2.47, 60); i = np.c_[-.36 + .86 * np.cos(b), .16 + .86 * np.sin(b)]   # 三日月
    k.fill(tf(np.r_[o, i], .40, .36, .165, .1), "fff6dc"); star(k, .385, .385, .05, col="fff6dc")
    hill = np.c_[np.linspace(-.8, .8, 60), -.50 + .05 * np.sin(np.linspace(-.8, .8, 60) * 5 + .6)]; hy = lambda x: np.interp(x, *hill.T)
    k.line(hill, .013)
    for x, s in ((-.52, .25), (-.38, .18), (.50, .24), (.62, .16), (.37, .15)): fir(k, x, hy(x) - .01, s, .010)
    def house(x, w, hh, roof, lit=1):
        y = hy(x) - .012; k.line([(x - w, y), (x - w, y + hh), (x, y + hh + roof), (x + w, y + hh), (x + w, y)], .011); k.line([(x - w * 1.3, y + hh - roof * .3), (x, y + hh + roof), (x + w * 1.3, y + hh - roof * .3)], .015)
        for u in ((-.45, .45) if lit == 2 else (0,)): k.fill([(x + u * w - .016, y + hh * .35), (x + u * w + .016, y + hh * .35), (x + u * w + .016, y + hh * .8), (x + u * w - .016, y + hh * .8)], "ffd98a")
    house(-.18, .085, .10, .09, 2); house(.21, .070, .085, .08, 2); house(.02, .058, .17, .15)          # 真ん中は教会
    k.line([(.02, hy(.02) + .30), (.02, hy(.02) + .385)], .010); k.line([(-.008, hy(.02) + .358), (.048, hy(.02) + .358)], .010)
    for p in ((-.02, .36, .075), (.56, .20, .05), (-.40, -.18, .055), (.12, -.20, .05), (-.68, .20, .05)): twinkle(k, *p)
    scatter(k, rng, 60, .05, .80, (.004, .013), [(-.2, .13, .24), (.4, .36, .17)])
    k.glow(.022, .55, "9fd0ff"); return col, h, k.out()

def bells(n=1024):
    """柊: 葡萄酒の赤から薔薇色、金の灯りへ。リボンで結んだ鐘と柊、杖の飴。"""
    col, h = ground(n, [(-.95, "ffd2b0"), (-.74, "f0857a"), (-.46, "cc344a"), (.0, "a51934"), (.38, "6a0f28"), (.9, "2a0512")], "25040f", "ffd9b0", 5, "3a0716")
    k = Ink(n); rng = np.random.default_rng(4); G = "ffe2a0"
    bell(k, -.135, -.06, .27, -.30, .017); bell(k, .155, -.09, .25, .34, .017); bow(k, .0, .20, .25, .04, .016)
    for m in (1, -1):
        holly(k, m * .10, -.42, .30, -m * 1.25, .013); holly(k, m * .12, -.46, .24, -m * 1.95, .012)
    for p in ((0, -.42), (-.062, -.475), (.062, -.478)): k.dot(*p, .040, "ff5a5f"); k.line(circ(*p, .040), .009); k.dot(p[0] - .012, p[1] + .013, .009)
    cane(k, -.58, .02, .19, .30); cane(k, .56, .00, .17, -.55)
    bow(k, .44, .40, .17, -.25, .012, solid=True, col="fff4ea")                                    # 絵の具の照りの代わりのリボン
    snowflake(k, -.42, .42, .105, 1, .2, .011); snowflake(k, .02, .58, .07, 2, .1, .009)
    for a in np.linspace(-2.72, -.42, 25): k.dot(.755 * np.cos(a), .755 * np.sin(a), .011 if round(a * 10.9) % 2 else .017, G)
    for p in ((-.30, .22, .06), (.36, .12, .055), (-.66, -.24, .05), (.66, -.22, .06), (.24, .52, .045)): twinkle(k, *p, col=G)
    scatter(k, rng, 34, .3, .80, (.004, .011), [(-.14, -.06, .2), (.15, -.09, .2), (.44, .4, .17)], ("ffffff", G))
    k.glow(.022, .5, "ff9c8a"); return col, h, k.out()

def tree(n=1024):
    """聖樹: 樅の深緑から蝋燭の金へ。飾りつけた木と星、贈り物、輪に連なる灯り。"""
    col, h = ground(n, [(-.95, "f2dc92"), (-.76, "bfae55"), (-.50, "5c8d47"), (-.06, "266e45"), (.34, "12492f"), (.9, "061d14")], "041710", "fff0b0", 8, "08261a")
    k = Ink(n); rng = np.random.default_rng(9); G, R, B = "ffdf8e", "ff6b62", "9fe4ff"
    star(k, 0, .47, .092, col="fff3c8"); twinkle(k, 0, .47, .17, col=G, al=.6)
    E = [(.38, .10, .17), (.17, .15, .25), (-.05, .20, .34), (-.28, .26, .43)]; y0 = .38                     # 段: 上端, 上幅, 下幅
    for i, (t, a, b) in enumerate(E):
        yb = t - .19; a = 0 if i == 0 else a * .62
        for m in (1, -1):
            k.line(np.array([(m * a, t - .0), (m * (a * .5 + b * .5) * .93, t - .115), (m * b, yb)]), .017)
        s = np.linspace(-b, b, 61); sc = yb - .020 * np.abs(np.sin((s + b) / (2 * b) * np.pi * (3 + i))); k.line(np.c_[s, sc], .015)
        g = np.linspace(-1, 1, 7 + 2 * i)                                                                     # 斜めの電飾
        for j, u in enumerate(g): k.dot(u * b * .72, yb + .078 + .034 * u * (1 if i % 2 else -1), .0125, G)
    for x, y, c in ((-.07, .245, R), (.10, .02, B), (-.13, .03, G), (-.20, -.19, R), (.02, -.175, G), (.21, -.21, B), (-.30, -.42, G), (-.10, -.415, B), (.11, -.42, R), (.31, -.43, G)):
        k.dot(x, y, .027, c); k.dot(x - .008, y + .009, .007)
    k.line([(-.045, -.49), (-.045, -.565), (.045, -.565), (.045, -.49)], .013)
    gift(k, -.27, -.605, .065); gift(k, .20, -.60, .050); gift(k, .325, -.595, .062)
    bauble(k, -.50, .16, .095, G, style=0); bauble(k, .60, -.04, .080, G, style=2); k.line([(-.50, .31), (-.50, .60)], .006); k.line([(.60, .08), (.60, .52)], .006)
    bauble(k, .42, .34, .105, G, style=1); k.line([(.42, .50), (.42, .66)], .006)
    snowflake(k, -.33, .40, .085, 1, .1, .010); snowflake(k, -.60, -.18, .08, 1, .3, .010); snowflake(k, .20, .56, .06, 2, .1, .008)
    for i, a in enumerate(np.linspace(-2.95, -.19, 19)): k.dot(.765 * np.cos(a), .765 * np.sin(a), .017, (G, R, B)[i % 3])
    for p in ((-.20, .22, .055), (.27, .16, .055), (-.42, -.06, .05), (.44, -.30, .05)): twinkle(k, *p, col="fff3c8")
    scatter(k, rng, 30, .3, .80, (.004, .010), [(0, -.1, .4)], ("ffffff", G))
    k.glow(.022, .5, "ffe9a0"); return col, h, k.out()

EYES = {"holynight": holynight, "bells": bells, "tree": tree}

if __name__ == "__main__":        # 図案の早見: python src/xmas.py out.png
    import sys
    sr = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055); ims = []
    for f in EYES.values():
        c, h, o = f(800); m = o[..., 3:]; y, x = np.mgrid[1:-1:800j, -1:1:800j]; q = sr(c * (1 - m) + o[..., :3] * m); q[np.hypot(x, y) > 1] = .9; ims.append(q)
    Image.fromarray((np.clip(np.concatenate(ims, 1), 0, 1) * 255).astype("u1")).save(sys.argv[1])
