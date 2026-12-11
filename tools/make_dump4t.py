# -*- coding: utf-8 -*-
"""4t ダンプ（汎用）を、icon_kenki/03_3D_Mトラック4t.dwg の立体と面から組む。

  ★形は CAD に STLOUT で割らせたもの（DAM/kenki/work/dump4t/make_mesh.lsp → mesh/）。
    立体 11（運転台 1・車輪 10）と REGION 47（車体の骨組みと荷台の板。5mm の板にして割った）。
    ACIS を自前で三角形にすると面が落ちる（2026-09-08 実測で 46%）ので CAD に割らせた。
  ★図面の単位は m。ここで mm に直す。図面は前が −X、右が +Y。
  ★汎用に使うため、メーカー名は入れない。色は図面に無い（ByBlock と 253 だけ）ので、ここで決める。
  ★荷台（bed）は後ろの下の角を軸に傾けられるよう、部品の原点をその軸に置く（_parts.json の pivot）。

  座標: 原点 = 前軸と後ろの 2 軸の真ん中の真ん中・左右の真ん中・地面。+y = 前、+x = 右、z = 上。mm。

  使い方:
    python tools/make_dump4t.py models/dump4t
"""
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bt400 import write_glb                               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "DAM", "kenki", "work", "dump4t", "mesh")

# ---------------------------------------------------------------- 図面から読んだ数字（m）
FRONT_AXLE_X = 0.2054        # 前輪（s5・s10）の芯
REAR_AXLE_X = (3.4054 + 4.7213) / 2       # 後ろの 2 軸（s3,s4,s7,s9 と s1,s2,s6,s8）の真ん中
Y_MID = (0.0035 + 2.5357) / 2             # 荷台の幅の真ん中
X0 = (FRONT_AXLE_X + REAR_AXLE_X) / 2
# 荷台を傾ける軸: 荷台の床（r30）の後ろの下の角（x 6.350・z 1.482）
HINGE = (6.35044720, 1.48218370)

PARTS = {
    "cab": ["s0"],
    "wheels_front": ["s5", "s10"],
    "wheels_rear": ["s1", "s2", "s3", "s4", "s6", "s7", "s8", "s9"],
    "chassis": ["r%d" % i for i in range(29)] + ["r42"],
    "bed": ["r%d" % i for i in range(29, 42)] + ["r43", "r44", "r45", "r46"],
}

# ---------------------------------------------------------------- 色（図面に無いので決める）
COLOR = {"cab": (0.92, 0.93, 0.94, 1.0),            # 白
         "chassis": (0.15, 0.15, 0.16, 1.0),        # 黒っぽい灰
         "bed": (0.60, 0.62, 0.64, 1.0),            # 鉄の灰
         "wheels_front": (0.07, 0.07, 0.07, 1.0),
         "wheels_rear": (0.07, 0.07, 0.07, 1.0)}

# ★荷台の床（r30）と骨組みの上の板（r42）の下面が 0.09mm しか離れておらず、AR でちらつく。
#   骨組みの上の板を 10mm 下げる（荷台を傾けると見える面）
SHIFT = {"r42": (0.0, 0.0, -0.010)}


def read_bbox():
    out = {}
    for ln in io.open(os.path.join(MESH, "_bbox.txt"), encoding="cp932"):
        if ln.startswith("#"):
            continue
        a = ln.rstrip("\n").split("\t")
        out[a[0]] = (np.array([float(x) for x in a[1:4]]), np.array([float(x) for x in a[4:7]]))
    return out


def read_stl(path):
    V = []
    for ln in io.open(path, encoding="ascii", errors="replace"):
        a = ln.split()
        if a and a[0] == "vertex":
            V.append([float(a[1]), float(a[2]), float(a[3])])
    v = np.array(V, dtype=float)
    return v, np.arange(len(v)).reshape(-1, 3)


def weld(v, t, tol=2):
    key = np.round(v, tol)
    uq, inv = np.unique(key, axis=0, return_inverse=True)
    tt = inv[t]
    keep = (tt[:, 0] != tt[:, 1]) & (tt[:, 1] != tt[:, 2]) & (tt[:, 2] != tt[:, 0])
    return uq, tt[keep]


# ★車輪は図面の曲面の割り方が細かく 1 本 約 2.2 万三角形ある（AR に重すぎる）。形を保って減らす
DECIMATE = {"wheels_front": 1200, "wheels_rear": 1200}


def decimate(v, t, target):
    """open3d の二次誤差法で三角形を target まで減らす"""
    import open3d as o3d
    m = o3d.geometry.TriangleMesh(o3d.utility.Vector3dVector(v), o3d.utility.Vector3iVector(t))
    m = m.simplify_quadric_decimation(target_number_of_triangles=int(target))
    m.remove_degenerate_triangles()
    m.remove_unreferenced_vertices()
    return np.asarray(m.vertices), np.asarray(m.triangles)


def to_machine(p):
    """図面の座標（m・前 −X・右 +Y）→ 機械の座標（mm・+y 前・+x 右）"""
    return np.c_[(p[:, 1] - Y_MID) * 1000.0, -(p[:, 0] - X0) * 1000.0, p[:, 2] * 1000.0]


def piece(name, bb):
    lo, hi = bb[name]
    v, t = read_stl(os.path.join(MESH, name + ".stl"))
    # ★STLOUT は 0 以上へずらす。CAD の外接箱の【真ん中】で戻す（曲面の三角形は少し内側を通る）
    v = v + ((lo + hi) / 2 - (v.min(axis=0) + v.max(axis=0)) / 2)
    if name in SHIFT:
        v = v + np.array(SHIFT[name])
    return to_machine(v), t


def build(pivot_local=False):
    """{部品: {色: (頂点, 三角形)}}。pivot_local=True なら荷台を軸が原点の座標で返す"""
    bb = read_bbox()
    hinge = to_machine(np.array([[HINGE[0], Y_MID, HINGE[1]]]))[0]
    out = {}
    for part, names in PARTS.items():
        V, T, n = [], [], 0
        for nm in names:
            v, t = piece(nm, bb)
            if part in DECIMATE:
                v, t = weld(v, t)
                v, t = decimate(v, t, DECIMATE[part])
            V.append(v)
            T.append(t + n)
            n += len(v)
        v, t = weld(np.concatenate(V), np.concatenate(T))
        if part == "bed" and pivot_local:
            v = v - hinge
        out[part] = {COLOR[part]: (v, t)}
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/dump4t"
    os.makedirs(out, exist_ok=True)
    parts = build(pivot_local=True)
    hinge = to_machine(np.array([[HINGE[0], Y_MID, HINGE[1]]]))[0]
    index, allv = {}, []
    for name, groups in parts.items():
        write_glb(os.path.join(out, name + ".glb"), groups, name=name)
        v = np.concatenate([g[0] for g in groups.values()])
        nt = sum(len(g[1]) for g in groups.values())
        lo, hi = v.min(axis=0), v.max(axis=0)
        index[name] = {"file": name + ".glb", "tris": int(nt),
                       "min": [round(float(x), 1) for x in lo], "max": [round(float(x), 1) for x in hi]}
        if name == "bed":
            index[name]["pivot"] = [round(float(x), 1) for x in hinge]
            index[name]["note"] = "部品の原点 = 荷台を傾ける軸（荷台の床の後ろの下の角）。置くときは pivot へ動かし、x 軸まわりに回す"
            v = v + hinge
        allv.append(v)
        print("  %-13s 三角形 %5d  x %6.0f..%6.0f  y %6.0f..%6.0f  z %5.0f..%5.0f"
              % (name, nt, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    io.open(os.path.join(out, "_parts.json"), "w", encoding="utf-8",
            newline="\n").write(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    a = np.concatenate(allv)
    lo, hi = a.min(axis=0), a.max(axis=0)
    print("\n全体  全長 %.0f / 全幅 %.0f / 全高 %.0f（mm）/ 三角形 %d"
          % (hi[1] - lo[1], hi[0] - lo[0], hi[2] - lo[2], sum(x["tris"] for x in index.values())))
    print("荷台の軸 (mm) =", [round(float(x), 1) for x in hinge])


if __name__ == "__main__":
    main()
