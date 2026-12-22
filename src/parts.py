"""睫毛・仮の目・台座のメッシュ。すべて (頂点, 三角形, UV or None) を返す。"""
import numpy as np
from scipy.spatial import cKDTree
import spec as S

IRIS_R = 5.9          # 虹彩の半径
IRIS_Z = 6.5          # 虹彩の縁の奥行き(眼球中心から)
DISH = 0.55           # 虹彩の皿のくぼみ
DUST_Z = 7.7          # 光の粒や線画が浮かぶ深さ
DOME = 0.75           # 角膜ドームが眼球より前に出る量

def lathe(profile, seg=96):
    """(r, h) の断面を h 軸まわりに回す。"""
    p = np.asarray(profile, float); a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    v = np.stack([p[:, 0:1] * np.cos(a), p[:, 0:1] * np.sin(a), np.repeat(p[:, 1:2], seg, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(p) - 1), np.arange(seg), indexing="ij"); k = (j + 1) % seg
    A, B, C, E = i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j
    return v, np.concatenate([np.stack([A, B, C], -1).reshape(-1, 3), np.stack([A, C, E], -1).reshape(-1, 3)])

def eye():
    """眼球の局所座標: 中心が原点、＋z が視線。どの目もこの寸法を守れば挿し替えられる。"""
    R, r0 = S.EYE_R, IRIS_R; a0 = np.arcsin(r0 / R)
    a = np.linspace(np.pi, a0, 72)
    sclera = lathe(np.r_[np.c_[R * np.sin(a), R * np.cos(a)], [[r0 - .02, R * np.cos(a0) - .25], [r0 - .05, IRIS_Z - .05]]])
    r = np.linspace(r0, 1e-4, 24)
    iv, it = lathe(np.c_[r, IRIS_Z - DISH * (1 - (r / r0) ** 1.4)])
    iuv = np.c_[iv[:, 0], iv[:, 1]] / (2 * r0) + .5
    dv, dt = lathe([(5.35, DUST_Z), (1e-4, DUST_Z)])
    h0, top = R * np.cos(a0), R + DOME
    s = np.linspace(1, 0, 40); rr = r0 * np.sin(s * np.pi / 2) ** 1.0
    k = (rr / r0) ** 2
    dome = top - (top - h0) * (.72 * k + .28 * k ** 3)
    cornea = lathe(np.c_[np.maximum(rr, 1e-4), dome + .015])
    return {"Sclera": (*sclera, None), "Iris": (iv, it, iuv), "Dust": (dv, dt, np.c_[dv[:, 0], dv[:, 1]] / (2 * r0) + .5), "Cornea": (*cornea, None)}

def glitter(n=190, seed=2):
    """静止画用のラメ。(頂点, 三角形, 頂点色)。光っている片だけを明るくする。"""
    rng = np.random.default_rng(seed); V, T, C = [], [], []; a = np.arange(6) * np.pi / 3
    for i in range(n):
        q, t, s = 4.9 * np.sqrt(rng.random()), rng.uniform(0, 2 * np.pi), .022 + .075 * rng.random() ** 3
        c = [q * np.cos(t), q * np.sin(t), rng.uniform(7.0, 7.65)]; w = rng.uniform(0, 1)
        V.append(np.c_[s * np.cos(a + w), s * np.sin(a + w), 0 * a] + c); T += [[6*i, 6*i+j, 6*i+j+1] for j in range(1, 5)]
        C.append(np.tile((.72 + .28 * np.cos(2 * np.pi * (rng.random() + np.array([0, .33, .67])))) * (.5 + 1.4 * rng.random() ** 4), (6, 1)))
    return np.concatenate(V), np.array(T), np.concatenate(C)

def iris_plain(n=1024):
    """仮の目: 灰青のおとなしい虹彩。"""
    y, x = np.mgrid[1:-1:n*1j, -1:1:n*1j]; r = np.hypot(x, y); a = np.arctan2(y, x)
    rng = np.random.default_rng(1)
    f = sum(rng.normal() * np.cos(k * a + rng.uniform(0, 6.3) + 1.2 * np.sin(3 * r + k)) / k ** .45 for k in range(9, 150, 3))
    f = f / f.std()
    c = np.array([.30, .42, .50]) * (.55 + .75 * np.clip(r, 0, 1) ** 1.2)[..., None] * (1 + .17 * f)[..., None]
    ring = np.clip((r - .80) / .17, 0, 1)[..., None]; c = c * (1 - .86 * ring ** 1.5)
    col = np.exp(-((r - .47) / .07) ** 2)[..., None]; c = c * (1 - .4 * col) + np.array([.62, .60, .52]) * .4 * col
    p = np.clip((r - .385) / .025, 0, 1)[..., None]
    return np.clip(c * p + .008 * (1 - p), 0, 1)

def lashes(fv):
    """上まつげ。お顔のメッシュ頂点 fv からまぶたの縁の高さを読み取って植える。"""
    rng = np.random.default_rng(5); V, T = [], []; off = 0
    m = (fv[:, 0] > 4) & (fv[:, 2] > 14) & (np.abs(fv[:, 1]) < 9); near = fv[m]; tr = cKDTree(near[:, :2])
    c = S.curve(S.LID_UPPER, 600); side3 = np.array([[1, 0], [-.5, .87], [-.5, -.87]])
    for base in np.linspace(.115, .985, 33):
        clump = rng.normal(0, .12)
        for j in range(3):
            u = np.clip(base + (j - 1) * .0075 + rng.normal(0, .002), .03, .995); k = int(u * 598)
            tg = c[k+1] - c[k]; tg /= np.linalg.norm(tg); nr = np.array([-tg[1], tg[0]])
            q = c[k] + [S.EYE_X, 0] + nr * .06
            z = near[tr.query(q, k=14)[1], 2]; root = np.r_[q, np.quantile(z, .72)]
            fan = np.interp(u, [0, .35, 1], [-.28, .02, .95]) + clump + (j - 1) * .07
            L = np.interp(u, [0, .2, .55, .85, 1], [1.7, 3.0, 4.1, 5.0, 4.2]) * rng.uniform(.88, 1.08) * (1.06 if j == 1 else .93)
            out = np.array([np.sin(fan), .02, np.cos(fan)]); out /= np.linalg.norm(out)
            s = np.linspace(0, 1, 9)[:, None]
            p = root + out * L * (s - .26 * s ** 2.2) + np.array([.12 * np.sin(fan), 1, 0]) * L * (-.10 * s + .80 * s ** 2.1)
            w = .07 * (1 - s[:, 0] ** 1.6) + .004
            d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True)
            e1 = np.cross(d, [1, 0, .01]); e1 /= np.linalg.norm(e1, axis=1, keepdims=True); e2 = np.cross(d, e1)
            ring = p[:, None] + w[:, None, None] * (side3[:, 0][None, :, None] * e1[:, None] + side3[:, 1][None, :, None] * e2[:, None])
            for sx in (1, -1):
                V.append(ring.reshape(-1, 3) * [sx, 1, 1])
                for a in range(8):
                    for b in range(3):
                        A, B, C, E = a*3+b, a*3+(b+1)%3, (a+1)*3+(b+1)%3, (a+1)*3+b
                        q4 = [(A, B, C), (A, C, E)]
                        T += [[off+i for i in (t if sx > 0 else t[::-1])] for t in q4]
                off += 27
    return np.concatenate(V), np.array(T), None

def stand():
    """首を受ける低い台座。"""
    pr = [(1e-3, -60), (21, -60), (21.8, -59.6), (22, -58.8), (22, -56.6), (21.6, -55.6), (20.6, -55.0), (17.4, -54.4), (16.6, -53.2), (16.2, -53), (1e-3, -53)]
    v, t = lathe(pr, 160)
    v = np.c_[v[:, 1], v[:, 2], v[:, 0]]; v[:, 2] += -2.0
    return v, t, None
