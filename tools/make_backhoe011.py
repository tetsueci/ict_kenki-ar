# -*- coding: utf-8 -*-
"""小型バックホウ 0.11m3 級を、動く部品に分けて組む（旋回・ブームスイング・ブーム・アーム・バケット・排土板）。

  元: ◎◆小型バックホウ0.11m3.dwg（ダイナミックブロック）。立体は CAD の STLOUT で割ったもの
      （DAM/kenki/work/bh011/mesh/。s0〜s57 = 車体のブロック、s58〜s122 = ブームのブロックの立体、
        s123〜 = シリンダの面）。ブームのブロックの中の番号 k との対応は sid()
      （書き出しの順が入れ替わっていたので、立体の外接箱で全部突き合わせた）。
  ★図面で動くのはアーム・バケット・バケットリンク 2 つ。どの立体が一緒に動くか、支点がどこかは、
    値を 1 つずつ変えて測った（work/bh011/probe.lsp）。ブーム・旋回・スイング・排土板の支点はピンの立体の芯。
  ★図面はリンク②の先とピンが約 70mm 離れている（説明書に「手動で合わせる」とある）。
    ここでは 4 節リンクを解いて、いつもつながるようにした。
  ★ブーム・アーム・バケットのシリンダは筒の面だけなので、同じ太さ・長さの丸棒で作り直した。
    ロッドは筒の中に隠れる分まで長くして、伸ばしても切れないようにした。

  座標: 原点 = 旋回の軸・地面。+y = 前、+x = 右、z = 上。mm。図面の形が全部 0 度。

  使い方:
    python tools/make_backhoe011.py models/backhoe011
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_parts as mp                                         # noqa: E402
from make_bt400 import write_glb                               # noqa: E402
from make_pump import rot                                       # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "DAM", "kenki", "work", "bh011", "mesh")

INS = np.array([0.948481, 1.18622, 0.47142])     # ブームのブロックの挿入点 = 旋回の軸
NRM = np.array([-0.00279205, -0.999996, 0.0])    # 同じく法線（ほぼ右向き）
GROUND = -0.00408376                             # 履帯の下面


def U(x, y, z=0.05):
    """ブームのブロックの座標（前・上・右、m）→ 機械の座標（mm）"""
    return np.array([z, x, y + INS[2] - GROUND]) * 1000.0


def L(x, z, y=0.85):
    """車体のブロックの座標（前・上・左右、m）→ 機械の座標（mm）"""
    return np.array([0.85 - y, x + 0.853417, z - 0.00103514 - GROUND]) * 1000.0


# ---------------------------------------------------------------- 支点（ピンの立体の芯）
P = {
    "swing": U(0.711, 0.0), "boom": U(0.807162, 0.555224), "arm": U(2.113627, 2.688646),
    "bucket": U(2.956992, 1.673489), "lever": U(2.838587, 1.828433), "link": U(2.924932, 1.485203),
    "boom_a": U(0.983447, 0.303131), "boom_b": U(1.045558, 1.707634),
    "arm_a": U(1.031600, 2.276420), "arm_b": U(2.044500, 2.992500),
    "bkt_a": U(2.455000, 2.751000), "blade": L(-0.480, 0.2865),
    "bl_a": L(0.2675, 0.2665), "bl_b": L(-0.2875, 0.4785),
    "sw_a": U(0.345, 0.196, 0.4195), "sw_b": U(0.779, 0.196, 0.303),
}
LEVER, LINK = 310.072, 280.6        # リンク②（先のピンまで）とリンク①の長さ
X, Z = [1, 0, 0], [0, 0, 1]

#         親, 支点, 軸, 車体の立体, ブームのブロックの立体
TREE = {
    "base":       (None, None, None, list(range(0, 39)) + list(range(50, 58)), [0]),
    "blade":      ("base", "blade", X, [39, 40, 41, 42, 46, 47, 49], []),
    "blade_cyl0": ("blade", "bl_a", X, [43, 45], []),
    "blade_cyl1": ("base", "bl_b", X, [44, 48], []),
    "turret":     ("base", None, Z, [], list(range(1, 13)) + [15] + list(range(51, 65))),
    "swing":      ("turret", "swing", Z, [], [13, 14, 16, 17, 18, 19, 20, 21, 22, 47, 50]),
    "swing_cyl0": ("turret", "sw_a", Z, [], [49]),
    "swing_cyl1": ("swing", "sw_b", Z, [], [46]),
    "boom":       ("swing", "boom", X, [], [23, 24, 25, 26, 28, 33, 34, 35]),
    "boom_cyl0":  ("swing", "boom_a", X, [], []),
    "boom_cyl1":  ("boom", "boom_b", X, [], []),
    "arm":        ("boom", "arm", X, [], [27, 29, 30, 31, 32, 40, 44]),
    "arm_cyl0":   ("boom", "arm_a", X, [], []),
    "arm_cyl1":   ("arm", "arm_b", X, [], []),
    "bucket":     ("arm", "bucket", X, [], [41, 42, 43, 45]),
    "lever":      ("arm", "lever", X, [], [37, 38]),
    "link":       ("bucket", "link", X, [], [36, 39]),
    "bucket_cyl0": ("arm", "bkt_a", X, [], []),
    "bucket_cyl1": ("lever", "tip", X, [], []),
}
# シリンダ: 筒の部品, ロッドの部品, 筒の長さ・半径, ロッドの長さ・半径（丸棒で作るもの）, ピンの間の最短・最長
CYL = {
    "boom":   ("boom_cyl0", "boom_cyl1", 783, 50, 740, 20, 815, 1440),
    "arm":    ("arm_cyl0", "arm_cyl1", 785, 50, 740, 20, 815, 1440),
    "bucket": ("bucket_cyl0", "bucket_cyl1", 678, 40, 640, 18, 705, 1270),
    "blade":  ("blade_cyl0", "blade_cyl1", None, None, None, None, 480, 665),
    "swing":  ("swing_cyl0", "swing_cyl1", None, None, 300, 20, 310, 600),
}
CONTROLS = ["turret", "swing", "boom", "arm", "bucket", "blade"]
YEL, ROD = mp.rgba(2), mp.rgba(252)


def circ(c0, r0, c1, r1):
    """2 つの円の交点（y,z の面）。2 つとも返す"""
    d = c1 - c0
    n = np.linalg.norm(d)
    a = (r0 * r0 - r1 * r1 + n * n) / (2 * n)
    h2 = r0 * r0 - a * a
    if h2 < 0:
        return None
    m, q = c0 + d * a / n, np.array([-d[1], d[0]]) / n * math.sqrt(h2)
    return m + q, m - q


def tube(a, b, r, n=24):
    """a から b への丸棒（両端を閉じる）"""
    w = (b - a) / np.linalg.norm(b - a)
    u = np.cross(w, [0, 0, 1.0] if abs(w[2]) < 0.9 else [1.0, 0, 0])
    u /= np.linalg.norm(u)
    s = np.cross(w, u)
    th = np.arange(n) * 2 * math.pi / n
    ring = r * (np.outer(np.cos(th), u) + np.outer(np.sin(th), s))
    v = np.r_[a + ring, b + ring, [a], [b]]
    t = []
    for i in range(n):
        j = (i + 1) % n
        t += [(i, j, n + j), (i, n + j, n + i), (2 * n, j, i), (2 * n + 1, n + i, n + j)]
    return v, np.array(t)


def ang(v):
    return math.degrees(math.atan2(v[1], v[0]))


def sid(k):
    """ブームのブロックの中の番号 → 書き出しの番号"""
    return 75 + k if k < 20 else 38 + k if k < 37 else 58 + k


_C = {}


def parts():
    """{部品: {色: (頂点（機械の座標・0 度）, 三角形)}}, {部品: pivot}"""
    if _C:
        return _C["g"], _C["p"]
    ax = np.array([-NRM[1], NRM[0], 0.0])
    got = {}
    for nm, v, t, aci, *_ in mp.read(MESH):
        i = int(nm[1:])
        if i < 58:
            w = np.c_[INS[1] - v[:, 1], v[:, 0] - INS[0], v[:, 2] - GROUND]
        else:
            q = v - INS
            w = np.c_[q @ NRM, q @ ax, v[:, 2] - GROUND]
        got[i] = (w * 1000.0, t, mp.rgba(aci))
    # リンクの先のピン: 図面のリンク②の先に近いほうの交点
    drawn = U(3.134, 1.736)[1:]
    tip = min(circ(P["lever"][1:], LEVER, P["link"][1:], LINK), key=lambda q: np.linalg.norm(q - drawn))
    P["tip"] = np.array([P["lever"][0], *tip])
    fix = {"lever": ang(tip - P["lever"][1:]) - ang(drawn - P["lever"][1:]),
           "link": ang(tip - P["link"][1:]) - ang(U(3.141, 1.6635)[1:] - P["link"][1:])}
    g, pv, used = {}, {}, set()
    for nm, (par, key, a, low, up) in TREE.items():
        pv[nm] = P[key] if key else np.zeros(3)
        ids = list(low) + [sid(k) for k in up]
        used |= set(ids)
        c = {}
        for i in ids:
            v, t, col = got[i]
            if nm in fix:                              # 図面のリンクを、つながる向きへ回しておく
                v = (v - pv[nm]) @ rot(X, fix[nm]).T + pv[nm]
            V, T = c.get(col, (np.zeros((0, 3)), np.zeros((0, 3), int)))
            c[col] = (np.r_[V, v], np.r_[T, t + len(V)])
        g[nm] = {k: mp.weld(V, T, 2) for k, (V, T) in c.items()}
    for nm, (b, r, lb, rb, lr, rr, *_x) in CYL.items():
        d = pv[r] - pv[b]
        d = d / np.linalg.norm(d)
        if lb:
            g[b][YEL] = tube(pv[b], pv[b] + d * lb, rb)
        if lr:
            g[r][ROD if nm != "swing" else YEL] = merge(g[r].get(ROD if nm != "swing" else YEL), tube(pv[r], pv[r] - d * lr, rr))
    rest = sorted(i for i in got if i not in used and i < 123)
    assert rest == [sid(48)], rest                     # 48 = スイングのロッド（丸棒に替えた）
    _C.update(g=g, p=pv, fix=fix)
    return g, pv


def merge(a, b):
    if a is None:
        return b
    return np.r_[a[0], b[0]], np.r_[a[1], b[1] + len(a[0])]


def solve(ps=None):
    """動かす角度（度）→ ({部品: (R, T)}, {シリンダ: ピンの間の長さ}, {部品: 角度})。
       リンクとシリンダの角度はここで決まる。組めない形は None"""
    ps = dict(ps or {})
    _, p = parts()
    A = {k: float(ps.get(k, 0)) for k in CONTROLS}
    # 4 節リンク（アームの座標。0 度と同じ側の交点を追う）
    c, lv = P["bucket"][1:], P["lever"][1:]
    lk = (rot(X, A["bucket"]) @ (P["link"] - P["bucket"]))[1:] + c
    s = circ(lv, LEVER, lk, LINK)
    if s is None:
        return None
    k0 = circ(lv, LEVER, P["link"][1:], LINK)
    side = int(np.argmin([np.linalg.norm(q - P["tip"][1:]) for q in k0]))
    tip = s[side]
    A["lever"] = ang(tip - lv) - ang(P["tip"][1:] - lv)
    A["link"] = ang(tip - lk) - ang(P["tip"][1:] - P["link"][1:]) - A["bucket"]
    M = {}

    def put(nm):
        par, _, ax, *_ = TREE[nm]
        if par is None:
            M[nm] = (np.eye(3), np.zeros(3))
            return
        R, T = M[par]
        M[nm] = (R @ rot(ax, A.get(nm, 0)), R @ (p[nm] - p[par]) + T)
    cyl = {x for q in CYL.values() for x in q[:2]}
    for nm in TREE:
        if nm not in cyl:
            put(nm)
    D = {}
    for nm, (b, r, *_x) in CYL.items():
        W = {}
        for q in (b, r):
            par = TREE[q][0]
            W[q] = M[par][0] @ (p[q] - p[par]) + M[par][1]
        D[nm] = float(np.linalg.norm(W[r] - W[b]))
        for q, o in ((b, r), (r, b)):
            R, _ = M[TREE[q][0]]
            now, old = R.T @ (W[o] - W[q]), p[o] - p[q]
            i = (0, 1) if TREE[q][2] == Z else (1, 2)
            A[q] = ang(now[list(i)]) - ang(old[list(i)])
            put(q)
    return M, D, {k: (v + 180) % 360 - 180 for k, v in A.items()}


def pose(ps=None):
    g, p = parts()
    M = solve(ps)[0]
    return {nm: {c: ((v - p[nm]) @ M[nm][0].T + M[nm][1], t) for c, (v, t) in g[nm].items()} for nm in TREE}


# 立体どうしが当たる手前で止めるもの（絵を見て決めた）
CAP = {"blade": (-15, 20), "boom": (-105, 20), "bucket": (-20, 150)}


def limits():
    """動かせる角度（度）。シリンダの長さが範囲の中で、同じ向きに伸び縮みする間だけ"""
    out = {"turret": (-180, 180)}
    for nm in CONTROLS[1:]:
        lo, hi = CYL[nm][6:8]
        r = []
        for s in (-1, 1):
            a, d, sg = 0, solve()[1][nm], 0
            while abs(a) < 170 and CAP.get(nm, (-999, 999))[0] <= a + s <= CAP.get(nm, (-999, 999))[1]:
                q = solve({nm: a + s})
                if q is None or not lo <= q[1][nm] <= hi:
                    break
                e = q[1][nm] - d
                if e * sg < 0:
                    break
                a, d, sg = a + s, q[1][nm], e
            r.append(a)
        out[nm] = tuple(r)
    return out


LABEL = {"turret": "旋回", "swing": "ブームスイング", "boom": "ブーム", "arm": "アーム", "bucket": "バケット", "blade": "排土板"}


def build():
    return pose()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/backhoe011"
    os.makedirs(out, exist_ok=True)
    g, p = parts()
    lim = limits()
    index = {}
    for nm, (par, _, ax, *_x) in TREE.items():
        loc = {c: (v - p[nm], t) for c, (v, t) in g[nm].items()}
        write_glb(os.path.join(out, nm + ".glb"), loc, name=nm)
        v = np.concatenate([x[0] for x in loc.values()])
        e = {"file": nm + ".glb", "tris": int(sum(len(x[1]) for x in loc.values())),
             "min": [round(float(x), 1) for x in v.min(axis=0)], "max": [round(float(x), 1) for x in v.max(axis=0)]}
        if par:
            e.update(parent=par, pivot=[round(float(x), 1) for x in p[nm]], axis=ax)
        if nm in lim:
            e.update(label=LABEL[nm], limit=list(lim[nm]))
        index[nm] = e
    for b, r, *_x in CYL.values():
        index[b]["aim"], index[r]["aim"] = r, b
    index["lever"]["linkage"] = {"tip": [round(float(x), 2) for x in P["tip"]], "lever": LEVER, "link": LINK}
    index["base"]["note"] = (
        "子は親の pivot からの差で置き、axis まわりに回す（x まわりは正で先が上がる、z まわりは正で左へ回る）。図面の形が全部 0 度。"
        "人が動かすのは label のある 6 つ（limit は度）。aim のある部品は、aim の部品の pivot へ向くように回す（伸び縮みはこれで見える）。"
        "lever と link は、先のピン（linkage.tip）が両方で重なる角度に回す（解き方は tools/make_backhoe011.py の solve）")
    json.dump(index, open(os.path.join(out, "_parts.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=2)
    print(out, sum(e["tris"] for e in index.values()), lim, "link fix", {k: round(v, 1) for k, v in _C["fix"].items()})
    print({k: round(v) for k, v in solve()[1].items()})
    for nm in CONTROLS[1:]:
        for a in lim[nm]:
            print(nm, a, {k: round(v) for k, v in solve({nm: a})[1].items() if k == nm}, {k: round(v) for k, v in solve({nm: a})[2].items() if k in ("lever", "link")})


if __name__ == "__main__":
    main()
