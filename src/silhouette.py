"""正中の横顔線を測る。 python src/silhouette.py a.npz [b.npz] → y ごとの z(mm) と差"""
import sys, numpy as np
def midline(npz, x0=0.0, ys=np.arange(-35, 5.01, .1)):
    """x=x0 の断面で、それぞれの高さのいちばん前の z。"""
    d = np.load(npz); v, t = d["v"].astype(float), d["t"]; s = v[:, 0] - x0 - 1e-6; c = t[(np.sign(s[t]).min(1) < 0) & (np.sign(s[t]).max(1) > 0)]
    seg = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = c[:, i], c[:, j]; m = s[a] * s[b] < 0; k = np.where(m, s[a] / np.where(m, s[a] - s[b], 1), np.nan)[:, None]; seg.append(v[a] * (1 - k) + v[b] * k)
    S = np.stack(seg, 1)[:, :, 1:]; out = np.full(len(ys), np.nan)
    for i, y in enumerate(ys):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            p, q = S[:, a], S[:, b]; m = (p[:, 0] - y) * (q[:, 0] - y) <= 0; m &= np.isfinite(p[:, 0]) & np.isfinite(q[:, 0]) & (p[:, 0] != q[:, 0])
            if m.any(): out[i] = np.nanmax([out[i], (p[m, 1] + (q[m, 1] - p[m, 1]) * (y - p[m, 0]) / (q[m, 0] - p[m, 0])).max()])
    return ys, out
if __name__ == "__main__":
    P = [midline(f) for f in sys.argv[1:]]
    for i, y in enumerate(P[0][0]):
        if i % 5 == 0 and y < -11: print(f"{y:6.1f}", *(f"{p[1][i]:7.2f}" for p in P), f"{P[1][1][i]-P[0][1][i]:+6.2f}" if len(P) > 1 else "")
