"""焼いた光と形をひとまとめにし、pack.mjs へ渡す素の配列を書き出す。
    python src/pack.py head.npz bake.npz faceup.png 作業フォルダ """
import sys, os, json, numpy as np
from PIL import Image
import parts, spec as S
from faceup import SKIN, to_lin, X0, X1, Y0, Y1
npz, bk, up, out = sys.argv[1:5]; os.makedirs(out, exist_ok=True)
d, b = np.load(npz), np.load(bk); v, t, n = d["v"], d["t"], d["n"]
c = b["head"].astype("f8")
# 焼きムラを隣どうしでならす
from scipy.sparse import coo_matrix, diags
e = np.r_[t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]; A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2).tocsr(); A = ((A + A.T) > 0).astype("f8")
W = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
fine = np.exp(-(((np.abs(v[:, 0]) - S.EYE_X) / 11) ** 4 + (v[:, 1] / 9) ** 4)) * (v[:, 2] > 10)
fine = np.maximum(fine, np.exp(-((v[:, 0] / 8) ** 4 + ((v[:, 1] + 20) / 8) ** 4)) * (v[:, 2] > 20))[:, None]   # 目元と口もとは細部を残す
for i in range(20):
    k = .5 * (1 if i < 4 else 1 - np.clip(fine * 1.5, 0, 1)); c = (1 - k) * c + k * (W @ c)
light = c / to_lin(SKIN)                            # 受けた光(血色・透けを含む)。化粧の色は後から掛ける
enc = np.sqrt(np.clip(light / 2.0, 0, 1))           # shader: 2 * x * x
uv = np.c_[(v[:, 0] - X0) / (X1 - X0), 1 - (v[:, 1] - Y0) / (Y1 - Y0)]
# 背面には化粧を写さない: まず真横の縁へ、さらに奥では画像の最上段(素肌)へ逃がす
b0 = v[:, 2] < 0; uv[b0, 0] = np.where(v[b0, 0] >= 0, 1, 0); uv[v[:, 2] < -8, 1] = .012
man = {}
def put(name, **arr):
    man[name] = {}
    for k, a in arr.items():
        a = np.ascontiguousarray(a); f = f"{name}.{k}.bin"; a.tofile(os.path.join(out, f)); man[name][k] = [f, str(a.dtype), a.shape[1]]
put("Head", POSITION=v.astype("f4"), NORMAL=n.astype("f4"), TEXCOORD_0=np.clip(uv, 0, 1).astype("f4"), _BAKE=np.c_[np.round(enc * 4095) * 16, np.zeros(len(v))].astype("u2"), index=t.astype("u4"))
def normals(v, t):
    g = np.zeros_like(v); fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for i in range(3): np.add.at(g, t[:, i], fn)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)
def simple(name, v, t, uv=None):
    a = dict(POSITION=v.astype("f4"), NORMAL=normals(v, t).astype("f4"), index=np.asarray(t).astype("u4"))
    if uv is not None: a["TEXCOORD_0"] = np.c_[uv[:, 0], 1 - uv[:, 1]].astype("f4")
    put(name, **a)
simple("Lashes", *parts.lashes(v)); simple("Stand", *parts.stand())
for k, m in parts.eye().items(): simple(k, *m)
json.dump(man, open(os.path.join(out, "manifest.json"), "w"))
w = sys.argv[5]; os.makedirs(w, exist_ok=True)
Image.open(up).save(os.path.join(w, "faceup.jpg"), quality=92, subsampling=0)
from scipy.ndimage import gaussian_filter
sh = np.concatenate([gaussian_filter(b[k], (1.3, 1.3, 0), mode="nearest") for k in ("eyeL", "eyeR")], 1)      # 横に並べた2枚: 左=x>0 の目
Image.fromarray((np.sqrt(np.clip(sh / 2, 0, 1)) * 255 + .5).astype("u1")[::-1]).save(os.path.join(w, "eyelight.png"))
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
Image.fromarray((srgb(parts.iris_plain()) * 255 + .5).astype("u1")).save(os.path.join(w, "eye-plain.jpg"), quality=92)
