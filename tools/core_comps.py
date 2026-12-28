# GLB の三角形を、頂点を共有するつながり（連結成分）に分ける
import sys, numpy as np
sys.path.insert(0, "C:/Users/TEMP/github/DAM/kenki/work/core")
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
def comps(tris, tol=0.5):
    P = np.array([t for t, c in tris]).reshape(-1, 3)
    q = np.round(P / tol).astype(np.int64)
    _, vid = np.unique(q, axis=0, return_inverse=True); vid = vid.reshape(-1, 3)
    n = vid.max() + 1; f = np.arange(len(vid))
    # 三角形と頂点の 2 部グラフ
    r = np.concatenate([f, f, f]); c = np.concatenate([vid[:, 0], vid[:, 1], vid[:, 2]]) + len(vid)
    g = coo_matrix((np.ones(len(r)), (r, c)), shape=(len(vid) + n, len(vid) + n))
    k, lab = connected_components(g, directed=False)
    return lab[:len(vid)]


def circ3(p):
    (x1, y1), (x2, y2), (x3, y3) = p
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-6: return None, None
    ux = ((x1*x1 + y1*y1) * (y2 - y3) + (x2*x2 + y2*y2) * (y3 - y1) + (x3*x3 + y3*y3) * (y1 - y2)) / d
    uy = ((x1*x1 + y1*y1) * (x3 - x2) + (x2*x2 + y2*y2) * (x1 - x3) + (x3*x3 + y3*y3) * (x2 - x1)) / d
    c = np.array([ux, uy]); return c, np.linalg.norm(p[0] - c)
def ring(yz, rmin=15, rmax=250, it=4000, tol=1.5, seed=0):
    # 丸く並ぶ頂点をいちばん多く含む円（RANSAC）
    rng = np.random.default_rng(seed); best = (0, None, None)
    if len(yz) < 6: return best
    for _ in range(it):
        c, r = circ3(yz[rng.choice(len(yz), 3, replace=False)])
        if c is None or not (rmin <= r <= rmax): continue
        n = (np.abs(np.linalg.norm(yz - c, axis=1) - r) < tol).sum()
        if n > best[0]: best = (n, c, r)
    return best
