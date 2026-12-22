"""お顔と目が共有する寸法。単位 mm、1/3ドール相当。

座標系: x=向かって右(お顔は左右対称), y=上, z=正面。原点は両目の高さの中心線上。
"""
import numpy as np
from scipy.interpolate import CubicSpline

EYE_X = 15.0          # 眼球中心の左右距離(片側)
EYE_Y = 0.0
EYE_Z = 20.3
EYE_R = 9.5           # 眼球(強膜)の半径 = 直径19mm
EYE_CLEAR = 0.12      # 眼窩と眼球のすき間


def curve(points, n=600, closed=False):
    """制御点を通るなめらかな曲線を等間隔気味にサンプルする。"""
    p = np.asarray(points, float)
    if closed:
        p = np.vstack([p, p[:1]])
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** 0.5)]
    s = CubicSpline(t, p, bc_type="periodic" if closed else "natural")
    return s(np.linspace(0, t[-1], n))


# まぶたの開口。x は眼球中心からの相対(＋が目尻側)、y は目の高さから。
LID_UPPER = [(-8.3, -2.0), (-7.0, 0.5), (-4.4, 3.4), (-0.8, 4.9), (3.0, 4.55), (6.3, 2.5), (8.6, -0.7)]
LID_LOWER = [(-8.3, -2.0), (-6.4, -3.05), (-2.8, -4.35), (1.4, -4.75), (5.4, -3.6), (8.6, -0.7)]
# 二重の溝。
CREASE = [(-7.6, 1.9), (-5.2, 5.0), (-1.2, 7.1), (3.2, 6.8), (7.0, 4.6), (9.8, 1.4)]

# 口。y_m(x) = 唇の合わせ目、上唇・下唇の輪郭 (x>=0)。
MOUTH_W = 7.1
MOUTH_LINE = [(0, -23.35), (1.0, -23.25), (2.4, -22.95), (4.4, -23.0), (7.1, -22.35)]
LIP_TOP = [(0, -20.35), (0.7, -20.2), (1.8, -19.75), (3.4, -20.45), (5.4, -21.6), (7.1, -22.35)]
LIP_BOTTOM = [(0, -26.95), (1.6, -26.85), (3.4, -26.05), (5.4, -24.3), (7.1, -22.35)]


def lid_outline():
    up, lo = curve(LID_UPPER), curve(LID_LOWER)
    return np.vstack([up, lo[::-1][1:-1]])
