# -*- coding: utf-8 -*-
"""生コン車（アジテーター車）を、ドラムが回るように組む。2 種類。

  元: icon_kenki 部品集の ◎アジテーター車.dwg（DAM/kenki/work/pump/agitator.dwg に写した）。
      CAD の STLOUT で割った立体（DAM/kenki/work/pump/mesh3/、make_mesh.lsp の出力）を使う。
      図面には 3 台ある。大型（ブロック「アジテーター」）と 4t の 2 台（同じ形で色だけ違う）。
      4t は色の付いたほう（ブロック「0251rt」。図面では 1m 浮いているので地面へ下ろす）を使う。
  ★図面の単位は m。ここで mm・+y 前・+x 右・z 上に直す。
  ★ドラム（drum）は部品の原点を回る軸の上に置く。_parts.json の pivot・axis（ドラムの軸の向き、
    後ろ上がり）まわりに回す。軸は割った三角形の輪切りの中心から当てた。

  使い方:
    python tools/make_agitator.py <large|4t> models/<出力>
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_parts as mp                                         # noqa: E402
from make_bt400 import write_glb                               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "DAM", "kenki", "work", "pump", "mesh3")

# 図面の座標（m）→ 機械の座標の決め方
#   along: 車の長さの向きの図面の軸（0=X, 1=Y）、front: 前がその軸の + か −
#   axle_f / axle_r: 前輪の芯・後ろの軸（2 軸なら真ん中）の、その軸の上の値
#   mid: 左右の真ん中、z0: 地面の高さ
CFG = {
    "large": dict(block="アジテーター", along=1, front=-1, axle_f=743.88, axle_r=(747.24 + 748.56) / 2,
                  mid=(185715.92 + 185718.44) / 2, z0=0.0,
                  drum=["s83"], axis=(0.0, 0.9584, 0.2855), pt=(185717.18, 747.762, 2.437)),
    "4t": dict(block="0251rt", along=0, front=-1, axle_f=185715.36, axle_r=(185718.27 + 185718.27) / 2,
               mid=(753.71 + 755.89) / 2, z0=1.0,
               drum=["s28"], axis=(0.9224, 0.0, 0.3862), pt=(185717.895, 754.80, 2.907)),
}


def make(kind):
    c = CFG[kind]
    L0 = (c["axle_f"] + c["axle_r"]) / 2

    def to_m(p):
        p = np.atleast_2d(np.asarray(p, float))
        a = p[:, c["along"]]
        b = p[:, 1 - c["along"]]
        y = c["front"] * (a - L0) * 1000.0
        # 前を向いて右: 前が −Y なら右は −X、前が −X なら右は +Y
        sgn = -1.0 if c["along"] == 1 else 1.0
        x = sgn * -c["front"] * (b - c["mid"]) * 1000.0
        return np.c_[x, y, (p[:, 2] - c["z0"]) * 1000.0]

    return c, to_m


def build_local(kind):
    c, to_m = make(kind)
    pv = to_m(c["pt"])[0]
    ax = to_m(np.array(c["pt"]) + np.array(c["axis"]))[0] - pv
    ax /= np.linalg.norm(ax)
    if ax[2] < 0:
        ax = -ax
    parts = {"body": {}, "drum": {}}
    for nm, v, t, aci, top, k in mp.read(MESH):
        if top.split("#")[0] != c["block"]:
            continue
        part = "drum" if nm in c["drum"] else "body"
        vm = to_m(v) - (pv if part == "drum" else 0)
        g = parts[part]
        col = mp.rgba(aci)
        if col in g:
            V, T = g[col]
            g[col] = (np.r_[V, vm], np.r_[T, t + len(V)])
        else:
            g[col] = (vm, t)
    for p in parts:
        parts[p] = {col: mp.weld(V, T, 2) for col, (V, T) in parts[p].items()}
    return parts, pv, ax


KIND = os.environ.get("AGITATOR", "large")


def pose(ps=None, kind=None):
    import make_pump
    kind = kind or KIND
    parts, pv, ax = build_local(kind)
    ang = (ps or {}).get("drum", 0.0)
    R = make_pump.rot(ax, ang)
    out = {"body": parts["body"]}
    out["drum"] = {col: (v @ R.T + pv, t) for col, (v, t) in parts["drum"].items()}
    return out


def build():
    return pose()


def main():
    kind = sys.argv[1]
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    parts, pv, ax = build_local(kind)
    index = {}
    for name, g in parts.items():
        write_glb(os.path.join(out, name + ".glb"), g, name=name)
        v = np.concatenate([x[0] for x in g.values()])
        e = {"file": name + ".glb", "tris": int(sum(len(x[1]) for x in g.values())),
             "min": [round(float(x), 1) for x in v.min(axis=0)],
             "max": [round(float(x), 1) for x in v.max(axis=0)]}
        if name == "drum":
            e["parent"] = "body"
            e["pivot"] = [round(float(x), 1) for x in pv]
            e["axis"] = [round(float(x), 4) for x in ax]
            e["note"] = "部品の原点 = ドラムの軸の上の点。pivot へ置き、axis（後ろ上がりのドラムの軸）まわりに回す"
        index[name] = e
    json.dump(index, open(os.path.join(out, "_parts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(out, sum(e["tris"] for e in index.values()))


if __name__ == "__main__":
    main()
