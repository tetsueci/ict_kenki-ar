# -*- coding: utf-8 -*-
"""宙に浮いた部品を探す。

  組んだ形をばらばらの立体（頂点を共有しない塊）に分け、
  地面に着いている立体から「接している・重なっている」ものを順にたどる。
  たどり着けなかった立体が、宙に浮いている。

  ★接しているかは外接箱で見る（隙間 TOL 以下なら接している）。
    円柱の外接箱は角が実物より出っ張るので、甘めに出る。
    「浮いていない」と出ても、最後は絵で見ること。

    python tools/float_check.py <maker.py>
"""
import importlib.util
import os
import sys

import numpy as np

TOL = 2.0          # mm


def load(path):
    spec = importlib.util.spec_from_file_location("maker", path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(m)
    return m


def pieces(v, t):
    """頂点のつながりで塊に分ける"""
    par = np.arange(len(v))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b, c in t:
        for p, q in ((a, b), (b, c)):
            rp, rq = find(p), find(q)
            if rp != rq:
                par[rp] = rq
    roots = np.array([find(i) for i in range(len(v))])
    return [v[roots == r] for r in np.unique(roots)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    mk = load(sys.argv[1])
    P = []                                       # (部品名, 外接箱 lo, hi)
    for name, groups in mk.build().items():
        for col, (v, t) in groups.items():
            for q in pieces(v, t):
                P.append((name, q.min(axis=0), q.max(axis=0)))
    n = len(P)
    lo = np.array([p[1] for p in P])
    hi = np.array([p[2] for p in P])
    touch = np.all((lo[:, None, :] <= hi[None, :, :] + TOL) &
                   (lo[None, :, :] <= hi[:, None, :] + TOL), axis=2)
    seen = set(i for i in range(n) if lo[i, 2] <= TOL)
    todo = list(seen)
    while todo:
        i = todo.pop()
        for j in np.nonzero(touch[i])[0]:
            if j not in seen:
                seen.add(int(j))
                todo.append(int(j))
    s0 = getattr(mk, "S0", None)
    print("立体 %d 個 / 地面からたどれた %d 個" % (n, len(seen)))
    bad = [i for i in range(n) if i not in seen]
    for i in bad:
        extra = ""
        if s0 is not None:
            extra = "  （図の s %.0f..%.0f）" % (s0 - hi[i, 1], s0 - lo[i, 1])
        print("  ★浮いている  %-12s x %6.0f..%6.0f  y %6.0f..%6.0f  z %5.0f..%5.0f%s"
              % (P[i][0], lo[i, 0], hi[i, 0], lo[i, 1], hi[i, 1], lo[i, 2], hi[i, 2], extra))
    print("浮いている立体: %d 個" % len(bad))


if __name__ == "__main__":
    main()
