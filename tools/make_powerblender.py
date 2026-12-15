# -*- coding: utf-8 -*-
"""パワーブレンダー（地盤改良。バックホウ型の台車 + トレンチャ）を、動く部品に分けて組む。

  元: 11_3D_MパワーブレンダーA_200-08.dwg（打ち込んだ形）と 12_…B_200-08.dwg（引き上げた形）。
      CAD の STLOUT で割った立体（DAM/kenki/work/pb/mesh/。s0〜s11 = A、s12〜s23 = B）。
  ★A と B は同じ機械。B は A のブームを根元のピンで 60 度起こしたもの（アームとの角度は同じ、
    トレンチャは垂直のまま）。なので 1 台を動くように組み、A・B の形はどちらも角度で出す（poses）。
  ★図面の数字は 1m が 304.8（フィートと取り違えて保存されている）。1000/304.8 倍で、
    羽根の間隔 1,000・羽根の幅 500・履帯の外幅 2,800 mm とちょうどの数字になる。
  ★図面はブームとアームが 1 つの立体。幅の広いほう（372mm）がブーム、狭いほう（301mm）がアーム。
    側面の輪郭から 2 つに作り直した。アームの、ブームに隠れている縁は、両側の縁を直線で結んだ。
  ★図面では上部旋回体が履帯に対して 90 度回っている。部品は旋回 0 度 = 履帯の前を向く形で書くので、
    図面の形は turret 90 度。
  ★色は図面に無い（7 と 89 だけ）ので、ここで決めた。シリンダは図面に無いので付けていない。

  座標: 原点 = 旋回の軸・地面。+y = 前、+x = 右、z = 上。mm。

  使い方:
    python tools/make_powerblender.py models/powerblender
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_parts as mp                                         # noqa: E402
from make_bt400 import write_glb                               # noqa: E402
from make_pump import rot                                       # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "DAM", "kenki", "work", "pb", "mesh")
K = 1000.0 / 304.8
XC = 10.9                                  # 旋回の軸の X（旋回台の円の中心）
BOOM_X = (-175.0 - XC, 197.0 - XC)         # ブームの左右の面
ARM_X = (-140.0 - XC, 161.0 - XC)          # アームの左右の面
FOOT = (-136.7, 2069.8)                    # ブームの根元のピン（y, z）。A と B の動きから求めた
TIP = (8150.9, -84.4)                      # アームの先のピン。同じく A と B の動きから求めた

YEL, DARK = (0.93, 0.66, 0.10, 1.0), (0.17, 0.17, 0.18, 1.0)
GREY, STEEL = (0.45, 0.47, 0.49, 1.0), (0.28, 0.29, 0.31, 1.0)

#        親, 軸の向き
TREE = {"base": (None, None), "turret": ("base", [0, 0, 1]), "boom": ("turret", [1, 0, 0]),
        "arm": ("boom", [1, 0, 0]), "blade": ("arm", [1, 0, 0])}
POSES = {"A 打ち込み": {"turret": 90, "boom": 0, "arm": 0, "blade": 0},
         "B 引き上げ": {"turret": 90, "boom": 60, "arm": 0, "blade": -60}}


def raw(name):
    for nm, v, t, *_ in mp.read(MESH):
        if nm == name:
            return mp.weld(v * K - [XC, 0, 0], t, 1)
    raise KeyError(name)


def outline(v, t, x):
    """x の面にある三角形の縁を順にたどる → (n,2) の y,z"""
    on = np.abs(v[t][:, :, 0] - x).max(axis=1) < 1.0
    nxt, es = {}, set()
    for a, b, c in t[on]:
        es |= {(a, b), (b, c), (c, a)}
    for a, b in es:
        if (b, a) not in es:
            nxt[a] = b
    loops = []
    while nxt:
        s = next(iter(nxt))
        lp = [s]
        while nxt.get(lp[-1]) is not None:
            n = nxt.pop(lp[-1])
            if n == s:
                break
            lp.append(n)
        loops.append(v[lp][:, 1:])
    p = max(loops, key=lambda q: abs(area(q)))
    return p if area(p) > 0 else p[::-1]


def area(p):
    q = np.roll(p, -1, axis=0)
    return 0.5 * float(np.sum(p[:, 0] * q[:, 1] - q[:, 0] * p[:, 1]))


def clip_ears(p):
    cr = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])     # noqa: E731
    idx, out = list(range(len(p))), []
    while len(idx) > 3:
        for k in range(len(idx)):
            i, j, l = idx[k-1], idx[k], idx[(k+1) % len(idx)]
            s = cr(p[i], p[j], p[l])
            if s < -1e-6:
                continue
            if s > 1e-6:
                if any(min(cr(p[i], p[j], p[m]), cr(p[j], p[l], p[m]), cr(p[l], p[i], p[m])) >= 0
                       for m in idx if m not in (i, j, l)):
                    continue
                out.append((i, j, l))
            idx.pop(k)
            break
        else:
            raise RuntimeError("輪郭を三角形に割れない")
    return out + [tuple(idx)]


def extrude(p, x0, x1):
    n = len(p)
    v = np.r_[np.c_[np.full(n, x0), p], np.c_[np.full(n, x1), p]]
    t = []
    for a, b, c in clip_ears(p):           # +x から見て y 右・z 上なので、+x の面は左回りのまま
        t += [(n + a, n + b, n + c), (c, b, a)]
    for i in range(n):
        j = (i + 1) % n
        t += [(i, j, n + j), (i, n + j, n + i)]
    return v, np.array(t)


def elbow(boom):
    """ブームの先の丸み（半径いちばん外の点の集まり）に円を当てた中心 = アームのピン"""
    p = boom[boom[:, 0] > 5855]
    A = np.c_[2 * p, np.ones(len(p))]
    s = np.linalg.lstsq(A, (p ** 2).sum(axis=1), rcond=None)[0]
    r = np.linalg.norm(p - s[:2], axis=1)
    assert r.max() - r.min() < 2.0, "先の丸みが円に乗らない"
    return s[:2]


_C = {}


def parts():
    """{部品: {色: (頂点（旋回 0 度の機械の座標）, 三角形)}}, {部品: pivot}"""
    if _C:
        return _C["g"], _C["p"]
    v, t = raw("s2")
    b, a = outline(v, t, BOOM_X[1]), outline(v, t, ARM_X[1])
    e = elbow(b)
    tv, tt = raw("s1")
    tv = tv @ rot([0, 0, 1], 90).T         # 履帯を前後（y）の向きへ
    bv, bt, n = [], [], 0
    for i in range(3, 10):                 # 羽根 7 枚
        x, y = raw("s%d" % i)
        bv.append(x)
        bt.append(y + n)
        n += len(x)
    mv, mt = raw("s11")                    # 柱。羽根と側面が同じ面でちらつくので、左右を 10mm ずつ細くする
    mx = (mv[:, 0].min() + mv[:, 0].max()) / 2
    mv = np.c_[mv[:, 0] - 10.0 * np.sign(mv[:, 0] - mx), mv[:, 1:]]
    g = {"base": {DARK: (tv, tt)}, "turret": {YEL: raw("s0")},
         "boom": {YEL: extrude(b, *BOOM_X)}, "arm": {YEL: extrude(a, *ARM_X)},
         "blade": {GREY: (mv, mt), STEEL: raw("s10"), (0.60, 0.62, 0.64, 1.0): (np.concatenate(bv), np.concatenate(bt))}}
    p = {"base": np.zeros(3), "turret": np.zeros(3), "boom": np.array([0, *FOOT]),
         "arm": np.array([0, *e]), "blade": np.array([0, *TIP])}
    _C.update(g=g, p=p)
    return g, p


def pose(ps=None):
    """角度（度）→ 世界の座標。blade を書かなければ、トレンチャは垂直のまま"""
    ps = dict(ps or {})
    ps.setdefault("blade", -(ps.get("boom", 0) + ps.get("arm", 0)))
    g, p = parts()
    M, out = {}, {}
    for nm, (par, ax) in TREE.items():
        if par is None:
            M[nm] = (np.eye(3), np.zeros(3))
        else:
            R, T = M[par]
            M[nm] = (R @ rot(ax, ps.get(nm, 0)), R @ (p[nm] - p[par]) + T)
        R, T = M[nm]
        out[nm] = {c: ((v - p[nm]) @ R.T + T, t) for c, (v, t) in g[nm].items()}
    return out


def build():
    return pose(POSES["A 打ち込み"])


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/powerblender"
    os.makedirs(out, exist_ok=True)
    g, p = parts()
    index = {}
    for nm, (par, ax) in TREE.items():
        loc = {c: (v - p[nm], t) for c, (v, t) in g[nm].items()}
        write_glb(os.path.join(out, nm + ".glb"), loc, name=nm)
        v = np.concatenate([x[0] for x in loc.values()])
        e = {"file": nm + ".glb", "tris": int(sum(len(x[1]) for x in loc.values())),
             "min": [round(float(x), 1) for x in v.min(axis=0)], "max": [round(float(x), 1) for x in v.max(axis=0)]}
        if par:
            e.update(parent=par, pivot=[round(float(x), 1) for x in p[nm]], axis=ax)
        index[nm] = e
    index["base"]["note"] = ("子は親の pivot からの差で置き、axis まわりに回す（boom・arm・blade は正で先が上がる）。"
                             "全部 0 度で、前を向いてトレンチャを地面へ打ち込んだ形")
    index["blade"]["note"] = "トレンチャを垂直に保つには、boom と arm の角度の和を打ち消す角度で回す"
    index["base"]["poses"] = POSES
    json.dump(index, open(os.path.join(out, "_parts.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=2)
    print(out, sum(e["tris"] for e in index.values()), {k: np.round(v, 1).tolist() for k, v in p.items()})


if __name__ == "__main__":
    main()
