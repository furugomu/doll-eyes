"""お顔を陰関数(符号付き距離場ふう)で彫刻し、三角メッシュにする。

    python src/sculpt.py [格子間隔mm] [出力npz]
"""
import sys, time
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter
from skimage.measure import marching_cubes
from skimage.draw import polygon2mask
from scipy.spatial import cKDTree
import spec as S

f32 = np.float32


# ---- 小道具 -------------------------------------------------------------
def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25

def smax(a, b, k): return -smin(-a, -b, k)

def step(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

def gauss(x, y, cx, cy, sx, sy, rot=0.0):
    c, s = np.cos(rot), np.sin(rot)
    u, v = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c
    return np.exp(-0.5 * ((u / sx) ** 2 + (v / sy) ** 2))

def ellipsoid(P, c, r):
    x, y, z = P
    qx, qy, qz = (x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]
    k0 = np.sqrt(qx**2 + qy**2 + qz**2)
    k1 = np.sqrt((qx / r[0])**2 + (qy / r[1])**2 + (qz / r[2])**2) + 1e-6
    return k0 * (k0 - 1) / k1

def tube(P, pts, radii, squash=None):
    """折れ線に沿う太さの変わる管。pts は密にサンプルしておく。"""
    x, y, z = P
    shape = np.broadcast_shapes(x.shape, y.shape, z.shape)
    pts = np.asarray(pts, float); radii = np.asarray(radii, float)
    lo, hi = pts.min(0) - radii.max() - 6, pts.max(0) + radii.max() + 6
    out = np.full(shape, 6.0, f32)
    ix = np.where((x.ravel() > lo[0]) & (x.ravel() < hi[0]))[0]
    iy = np.where((y.ravel() > lo[1]) & (y.ravel() < hi[1]))[0]
    iz = np.where((z.ravel() > lo[2]) & (z.ravel() < hi[2]))[0]
    if min(len(ix), len(iy), len(iz)) == 0: return out
    sl = np.s_[ix[0]:ix[-1]+1, iy[0]:iy[-1]+1, iz[0]:iz[-1]+1]
    X, Y, Z = np.meshgrid(x.ravel()[sl[0]], y.ravel()[sl[1]], z.ravel()[sl[2]], indexing="ij")
    q = np.c_[X.ravel(), Y.ravel(), Z.ravel()]
    d, i = cKDTree(pts).query(q, workers=-1)
    out[sl] = np.minimum(6.0, (d - radii[i]).reshape(X.shape))
    return out

def poly_sdf(x, y, outline):
    """2次元の閉曲線までの符号付き距離(内側が負)。"""
    q = np.stack(np.broadcast_arrays(x, y), -1).reshape(-1, 2)
    d, _ = cKDTree(outline).query(q, workers=-1)
    from matplotlib.path import Path
    inside = Path(outline).contains_points(q)
    return np.where(inside, -d, d).reshape(np.broadcast_shapes(x.shape, y.shape)).astype(f32)

def line_dist(x, y, pts):
    q = np.stack(np.broadcast_arrays(x, y), -1).reshape(-1, 2)
    d, i = cKDTree(pts).query(q, workers=-1)
    sh = np.broadcast_shapes(x.shape, y.shape)
    return d.reshape(sh).astype(f32), (i / (len(pts) - 1)).reshape(sh).astype(f32)


# ---- 頭部のシルエット --------------------------------------------------
FRONT = [(0, -34.8), (3.6, -34.4), (7.8, -32.3), (15.8, -26.8), (23.0, -19.2), (27.8, -10.8),
         (30.0, -1.0), (31.2, 9), (31.6, 19), (29.0, 32.5), (22.0, 43.2), (11.5, 49.7), (0, 51.6)]
PROFILE_F = [(25.5, -34.8), (29.2, -34.1), (31.7, -32.1), (32.4, -30.0), (32.4, -27.4), (34.0, -22), (34.6, -15),
             (34.2, -7), (34.0, 1), (34.9, 9), (35.9, 18), (34.8, 29), (28.4, 40.5), (15, 49.2), (-3, 51.6)]
PROFILE_B = [(17, -32.8), (6, -28.2), (-6, -24.0), (-20, -19.5), (-31, -12), (-39, -1),
             (-42.5, 13), (-40.5, 28), (-32.5, 41), (-19, 49.0)]        # 顎先→後頭部。両端は PROFILE_F と共有

def head(P):
    x, y, z = P
    yy = y.ravel()
    # 輪郭は閉曲線として補間し、頭頂と顎先の接線を連続にする
    fr = S.curve(FRONT + [(-a, b) for a, b in FRONT[-2:0:-1]], 8000, closed=True)
    pr = S.curve(PROFILE_F + PROFILE_B[::-1], 8000, closed=True)
    w_c = curve_by_y(fr[fr[:, 0] >= 0])
    top, bot = pr[:, 1].argmax(), 0
    bot = pr[:, 1].argmin()
    pr = np.roll(pr, -bot, 0); top = pr[:, 1].argmax()
    f_c, b_c = curve_by_y(pr[:top + 1]), curve_by_y(pr[top:][::-1])
    YB, YT = max(pr[:, 1].min(), fr[:, 1].min()), min(pr[:, 1].max(), fr[:, 1].max())
    eps = 1e-3
    yc = np.clip(yy, YB + eps, YT - eps)
    w, F, B = w_c(yc), f_c(yc), b_c(yc)
    zc = PchipInterpolator([-34.8, -29.5, -20, -8, 5, 30, 52], [25.5, 14, 4, -3, -6, -5, -2])(yc)
    zc = np.clip(zc, B + 0.15 * (F - B), F - 0.15 * (F - B))
    n = PchipInterpolator([-34.8, -26, -12, 4, 20, 40, 52], [2.0, 2.05, 2.25, 2.4, 2.3, 2.1, 2.0])(yc)
    sh = (1, -1, 1)
    w, F, B, zc, n = (a.reshape(sh).astype(f32) for a in (w, F, B, zc, n))
    dz = z - zc
    hz = np.where(dz > 0, F - zc, zc - B)
    nn = np.where(dz > 0, n, 2.0).astype(f32)
    r = (np.abs(x / w) ** nn + np.abs(dz / hz) ** nn) ** (1 / nn)
    # 半径方向の距離に換算し、上下の縁では y 方向の距離も効かせる
    rad = np.sqrt(x**2 + dz**2)
    f = rad * (1 - 1 / np.maximum(r, 1e-3))
    f = np.maximum(f, np.maximum(YB - y, y - YT)).astype(f32)
    return f

def curve_by_y(pts):
    c = np.asarray(pts)
    c = c[c[:, 1].argmin():] if c[0, 1] < c[-1, 1] else c
    yy = np.maximum.accumulate(c[:, 1])
    k = np.r_[True, np.diff(yy) > 1e-7]
    return lambda q: np.interp(q, yy[k], c[k, 0])


# ---- お顔の全体 ----------------------------------------------------------
def field(x, y, z):
    x, y, z = (a.astype(f32) for a in (x[:, None, None], y[None, :, None], z[None, None, :]))
    P = (x, y, z)
    X2, Y2 = x[:, :, 0], y[:, :, 0]
    ex, ey = X2 - S.EYE_X, Y2 - S.EYE_Y
    f = normalize(head(P), x, y, z)
    front = step(4, 16, z)

    # --- 頬・こめかみ・口もと・顎の起伏
    d = np.zeros(np.broadcast_shapes(X2.shape, Y2.shape), f32)
    d += 1.9 * gauss(X2, Y2, 17.0, -13.5, 7.0, 6.5, -0.35)      # 頬
    d += 1.5 * gauss(X2, Y2, 0, -23.0, 7.0, 5.0)                 # 口もと
    d += 1.0 * gauss(X2, Y2, 0, -31.3, 4.2, 2.6)                 # 顎先
    d -= 0.9 * gauss(X2, Y2, 0, -28.4, 4.2, 1.4)                 # 下唇の下
    d += 0.3 * gauss(X2, Y2, 14.5, 9.5, 8.0, 2.8, -0.10)         # 眉の丘
    d -= 0.35 * gauss(X2, Y2, 9.6, -20.6, 1.6, 3.2, -0.5)         # 口角の外
    # --- 目のくぼみ
    d -= 3.4 * gauss(X2, Y2, S.EYE_X - 6.4, -1.8, 3.2, 3.6, 0.1)
    d -= 2.0 * gauss(X2, Y2, S.EYE_X + 0.5, 0.0, 7.5, 5.4)
    f = f - d[..., None] * front

    # --- 鼻
    t = np.linspace(0, 1, 120)
    bridge = S.curve([(0, 6.5, 29.8), (0, 0, 31.4), (0, -5, 33.4), (0, -9.5, 35.8), (0, -12.4, 37.6)], 120)
    br = np.interp(t, [0, .35, .7, 1], [2.4, 2.0, 1.8, 1.9])
    f = smin(f, tube(P, bridge, br), 4.5)
    f = smin(f, ellipsoid(P, (0, -12.9, 37.4), (2.3, 2.05, 2.4)), 2.2)
    f = smin(f, ellipsoid(P, (2.35, -13.75, 35.0), (1.6, 1.5, 2.3)), 1.9)
    f = smax(f, -ellipsoid(P, (1.3, -15.5, 36.6), (0.62, 1.1, 1.0)), 0.7)

    # --- 唇
    ax = np.abs(X2[:, 0])
    ym, yt, yb = (CubicSpline(*np.array(c, float).T, bc_type=((1, 0.0), (2, 0.0)))(np.minimum(ax, S.MOUTH_W))
                  for c in (S.MOUTH_LINE, S.LIP_TOP, S.LIP_BOTTOM))
    ym, yt, yb = (a[:, None] for a in (ym, yt, yb))
    q = np.clip(ax / S.MOUTH_W, 0, 1)[:, None]
    tu = (Y2 - ym) / np.maximum(yt - ym, .05)
    tl = (ym - Y2) / np.maximum(ym - yb, .05)
    def pillow(t, peak, meet, end):
        """唇の断面。0=合わせ目、1=輪郭。合わせ目へは丸く巻き込み、輪郭の外 end で肌へなだらかに消える。"""
        t = np.clip(t, 0, end)
        roll = meet + (1 - meet) * (1 - (1 - np.minimum(t / peak, 1)) ** 2.2) ** .62
        return np.where(t < peak, roll, (1 - np.clip((t - peak) / (end - peak), 0, 1) ** 2.2) ** 1.7)
    side = np.exp(-((ax - 2.3) / 1.5) ** 2)[:, None]; mid = np.exp(-(ax / 1.5) ** 2)[:, None]
    hu = 1.75 * (1 - q ** 2) ** .9 * (1 + .12 * mid + .06 * side)     # 上唇: まんなかに小さな粒
    hl = 2.45 * (1 - q ** 2) ** .9 * (1 - .03 * mid + .13 * side)     # 下唇: 左右にふたつの丸み
    lip = np.where(tu >= 0, hu * pillow(tu, .44, .42, 1.26), hl * pillow(tl, .54, .40, 1.24))
    lip = np.where(ax[:, None] <= S.MOUTH_W, lip, 0)
    lip -= .30 * np.exp(-((Y2 - ym) / 0.26) ** 2) * step(S.MOUTH_W + .4, S.MOUTH_W - 1.6, ax)[:, None]    # 合わせ目
    lip -= 0.42 * gauss(X2, Y2, 7.5, -22.3, 1.0, .9)                                                      # 口角のくぼみ
    # 人中
    ph = step(-20.2, -18.8, Y2) * step(-15.4, -16.8, Y2)
    lip += ph * (-0.42 * np.exp(-(X2 / .75) ** 2) + 0.22 * np.exp(-((X2 - 1.55) / .6) ** 2))
    dx = min(x.ravel()[1] - x.ravel()[0], 1)
    lip = gaussian_filter(np.concatenate([lip[::-1], lip], 0), 0.16 / dx)[lip.shape[0]:]
    f = f - lip[..., None] * step(26, 30, z)

    # --- 口元を土台ごと奥へ。面を z 方向にだけ滑らせるので、正面から見た輪郭と化粧の位置は変わらない
    f = slide(f, setback(X2, Y2, yt, yb), z)

    # --- まぶた: 眼球を薄く包む球殻をなめらかに足す
    E = (S.EYE_X, S.EYE_Y, S.EYE_Z)
    ball = np.sqrt((x - E[0])**2 + (y - E[1])**2 + (z - E[2])**2)
    f = smin(f, np.maximum(ball - (S.EYE_R + 1.15), 6 - z + 0 * ball), 3.2)
    outline = S.lid_outline()
    op = poly_sdf(ex, ey, outline)
    # 二重の溝と、その上のふっくら
    cd, ct = line_dist(ex, ey, S.curve(S.CREASE))
    cf = np.clip(np.sin(np.pi * ct), 0, 1) ** .6
    lid = -0.75 * np.exp(-(cd / .5) ** 2) * cf
    lid += 0.28 * gauss(X2, Y2, S.EYE_X + 1.5, 9.4, 6.5, 1.6, -.12)
    lid += 0.30 * np.exp(-((op - .55) / .55) ** 2) * step(1.0, -2.5, ey)    # 下まぶたの縁
    f = f - lid[..., None] * front
    # 開口と眼窩
    f = smax(f, -np.maximum(op[..., None], 14 - z), 0.7)
    f = np.maximum(f, -(ball - (S.EYE_R + S.EYE_CLEAR)))

    # --- 耳
    f = smin(f, ear(P), 1.2)

    # 顎裏は断面が一点に縮む特異点なので、そこだけ場をならす
    h = float(x.ravel()[1] - x.ravel()[0]); j = np.where(y.ravel() < -29)[0][-1] + 1
    fb = gaussian_filter(np.concatenate([f[:0:-1, :j], f[:, :j]], 0), 1.1 / h)[f.shape[0] - 1:]
    k = step(-32.6, -34.0, y[:, :j]); f[:, :j] = f[:, :j] * (1 - k) + fb * k

    # --- 首
    nz = -5.0 + (y + 20) * -0.10
    neck_r = 11.6 + 3.4 * step(-40, -60, y)
    neck = smax(np.sqrt(x**2 + (z - nz)**2) - neck_r, y + 12, 6.0)
    f = smin(f, neck, 5.0)
    f = smax(f, -54 - y, 1.2)
    return f

def setback(x, y, yt, yb):
    # 表は正中の値。脇では唇の輪郭が内へ寄る分だけ高さを読み替え、輪郭の外に段を残さない
    k = np.argmax(x[:, 0] > 5.0); hold = lambda c: np.where(x < 5.0, c, c[k]) - c[np.argmin(np.abs(x[:, 0]))]
    y0 = y; y = y - np.where(y > -23, hold(yt), hold(yb))
    ys, s = np.array(S.MOUTH_SETBACK).T
    s = PchipInterpolator(ys, s)(np.clip(y, ys[0], ys[-1]))
    # 正中では唇の上下で切り替え、脇では縦にも横にもゆるやかな山にして、頬に折り目を作らない
    wide = np.cos(np.pi * np.clip((y0 + 23.0) / 17.0, -.5, .5)) ** 2 * step(19, 2, x)
    s = np.where(s < 0, s * np.exp(-(x / 4.5) ** 2), s); w = step(1.5, 8.0, x); return s * (1 - w) + wide * w

def slide(f, s, z):
    """場を z 方向に s(x, y) だけ奥へずらす(4点の補間)。お顔の裏側は動かさない。"""
    zz = z.ravel(); h = zz[1] - zz[0]; i, j = np.where(np.abs(np.broadcast_to(s, f.shape[:2])) > 1e-4)
    g = f[i, j]; k = np.arange(len(zz)) + (s[i, j] / h)[:, None] * step(12, 18, zz)
    b = np.floor(k).astype(int); t = (k - b).astype(f32); at = lambda o: np.take_along_axis(g, np.clip(b + o, 0, len(zz) - 1), 1)
    p0, p1, p2, p3 = at(-1), at(0), at(1), at(2)
    f[i, j] = p1 + .5 * t * (p2 - p0 + t * (2 * p0 - 5 * p1 + 4 * p2 - p3 + t * (3 * (p1 - p2) + p3 - p0)))
    return f

def ear(P):
    x, y, z = P
    a = 0.34                                    # 耳たぶから見た開き
    c0 = np.array([28.0, -4.0, -6.0], f32)
    # 局所座標: u=前後(後ろが＋), v=上下, n=外向き
    dx, dy, dz = x - c0[0], y - c0[1], z - c0[2]
    tilt = 0.16
    u0, n0 = -dz * np.cos(a) + dx * np.sin(a), dx * np.cos(a) + dz * np.sin(a)
    u = u0 * np.cos(tilt) + dy * np.sin(tilt) * 1.0
    v = -u0 * np.sin(tilt) + dy * np.cos(tilt)
    near = (np.abs(dx) < 22) & (np.abs(dy) < 20) & (np.abs(dz) < 20)
    out = np.full(near.shape, 6.0, f32)
    U, V, N = (np.broadcast_to(q, near.shape)[near] for q in (u, v, n0))
    q = np.c_[U, V, N]
    def t3(pts, r):
        c = S.curve(pts, 400)
        rr = np.interp(np.linspace(0, 1, 400), np.linspace(0, 1, len(r)), r)
        d, i = cKDTree(c).query(q, workers=-1)
        return d - rr[i]
    plate = ellipsoid((U, V, N), (1.6, 1.0, .8), (6.0, 8.6, 1.7))
    lobe = ellipsoid((U, V, N), (-.4, -7.2, .6), (2.7, 3.0, 1.4))
    e = smin(plate, lobe, 2.0)
    e = smin(e, ellipsoid((U, V, N), (-1.0, .8, -2.2), (3.6, 7.2, 3.0)), 2.0)      # 付け根(頭とのすき間を埋める)
    helix = t3([(-1.6, 1.0, .6), (-3.0, 3.6, 1.6), (-1.6, 7.8, 2.4), (2.6, 9.6, 2.8), (6.4, 6.6, 2.9),
                (6.8, 1.2, 2.6), (4.6, -4.2, 2.0), (1.4, -8.0, 1.3)], [.6, 1.0, 1.15, 1.2, 1.2, 1.1, 1.0, .9])
    anti = t3([(1.4, 6.4, 1.4), (3.4, 3.2, 1.9), (3.7, -1.0, 2.0), (1.8, -4.6, 1.8), (-.6, -5.0, 1.7)],
              [.6, .95, 1.0, 1.0, .9])
    tragus = ellipsoid((U, V, N), (-3.0, -2.2, 1.6), (1.2, 1.9, 1.3))
    e = smin(e, helix, .9); e = smin(e, anti, .9); e = smin(e, tragus, 1.2)
    concha = ellipsoid((U, V, N), (.2, -.8, 2.2), (2.6, 3.7, 2.4))
    e = smax(e, -concha, .8)
    out[near] = np.minimum(6, e)
    return out

def normalize(f, x, y, z):
    h = float(x.ravel()[1] - x.ravel()[0])
    g = np.gradient(f, h)
    m = np.sqrt(g[0]**2 + g[1]**2 + g[2]**2)
    return f / np.clip(m, .35, 3)


def build(h):
    x = np.arange(0, 40 + h, h)
    y = np.arange(-57, 54 + h, h); z = np.arange(-45, 45 + h, h)
    f = field(x, y, z)
    f = np.concatenate([f[:0:-1], f], 0)         # 半分だけ計算し、x=0 を軸に鏡写し
    xs0 = -(len(x) - 1) * h
    v, t, n, _ = marching_cubes(f, 0.0, spacing=(h, h, h))
    v += [xs0, y[0], z[0]]
    # 法線は距離場の勾配から
    from scipy.ndimage import map_coordinates
    idx = ((v - [xs0, y[0], z[0]]) / h).T
    g = np.stack([map_coordinates(np.gradient(f, h, axis=a), idx, order=1) for a in range(3)], 1)
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-6)
    # 格子点すれすれで生じる潰れた三角形は、撮影時に光の粒になるので溶接して除く
    _, first, inv = np.unique(np.round(v / (h * .02)).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    v, g, t = v[first], g[first], inv.ravel()[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    tn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    if (tn * g[t[:, 0]]).sum() < 0: t = t[:, ::-1]
    return v.astype(f32), t.astype(np.int32), g.astype(f32)


if __name__ == "__main__":
    h = float(sys.argv[1]) if len(sys.argv) > 1 else .3
    out = sys.argv[2] if len(sys.argv) > 2 else "/tmp/face.npz"
    t0 = time.time(); v, t, n = build(h)
    print(f"{len(v)} verts {len(t)} tris, {time.time()-t0:.1f}s")
    np.savez(out, v=v, t=t, n=n)
