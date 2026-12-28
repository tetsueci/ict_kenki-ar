"""icon_kenki の core.dwg・cargo.dwg（DXF に書き出したもの）から重機のモデルを作る。

  python make_core.py <core.dxf> <cargo.dxf>

- 図面のブロック 3D部品N（ポリフェースメッシュ）が 1 台ずつ。どれも挿入点 0,0,0 で、図面の上に格子状に並んでいる
- バックホウは同じ車体にアタッチメントだけ違うものが組で並ぶ（core の 4〜11 / 12〜14 / 15〜17 / 18〜21）。
  三角形の 3 頂点がどれも組のほかの全台に（2mm 以内で）あれば車体、そうでなければアタッチメントとする
  （メッシュは 300 面ずつ機械的に切られ、三角形の割り方も台ごとに少し違うので、メッシュや三角形の一致では分けられない）。
  車体は組の 1 台目から取る。アンテナのように後ろにある違い（3D部品5）もそのアタッチメントに入る
- 図面は前が -x。モデルの決まり（mm、z が上、+y が前、+x が右、原点は下部走行体の中心の地面）へ (x, y) → (y, -x) で回す
- 出力: models/<id>/body.glb（バックホウは車体）、att_<n>.glb（アタッチメント）、_parts.json
  ★バックホウの組（FAM）は _core_src/<id>/ へ書く（git に入れない）。make_core_rig.py がそこを読み、
  関節で動く部品に分けて models/<id>/ へ書く
"""
import os, sys, json
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_parts as mp                                      # noqa: E402
from make_bt400 import write_glb                             # noqa: E402
from dxf_pfmesh import read                                  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
# 組: id, 図面の番号, アームの先で切る x（図面の座標。1 台目の位置で）, 名前
FAM = [("core_bh1", [4, 5, 6, 7, 8, 9, 10, 11], -31000.0),
       ("core_bh2", [12, 13, 14], -22300.0),
       ("core_bh3", [15, 16, 17], -12000.0),
       ("core_bh4", [18, 19, 20, 21], -10500.0)]
SINGLE = [("core_mini1", 1), ("core_mini2", 2), ("core_bh0", 3)]
TOL = 2.0
SRC = os.path.join(os.path.dirname(OUT), "_core_src")         # バックホウの組の分ける前の形（make_core_rig.py が読む）


def tris(B, i):
    T, C = [], []
    for v, t, c in B["3D部品%d" % i]:
        T.append(v[t]); C.append(np.full(len(t), 7 if c in (0, 256) else c))
    return np.concatenate(T), np.concatenate(C)


def offset(T0, T):
    # 1 台目とのずれ（図面の格子は 5000 / 10000 mm 刻み）: 重心が 1mm 以内で重なる三角形がいちばん多いずれ
    a, tb = T0.mean(1)[::7], cKDTree(T.mean(1))
    best = max(((dx, dy, 0.0) for dx in (-10000, 0, 10000) for dy in range(-30000, 30001, 5000)),
               key=lambda d: (tb.query(a + d, distance_upper_bound=1)[0] < 1).sum())
    return np.array(best)


def canon(T):
    idx = np.lexsort((T[:, :, 2], T[:, :, 1], T[:, :, 0]))
    return np.take_along_axis(T, idx[:, :, None], 1).reshape(len(T), 9)


def place(T, ref):
    # 図面 → モデル: ref（図面の座標の原点にする点）を引いて (x, y) → (y, -x)
    P = T - ref
    return np.stack([P[..., 1], -P[..., 0], P[..., 2]], -1)


def origin(T):
    # 下部走行体（地面から 400mm まで）の xy の中心
    p = T.reshape(-1, 3); low = p[p[:, 2] < 400]
    c = (low.min(0) + low.max(0)) / 2
    return np.array([c[0], c[1], 0.0])


def groups(T, C):
    g = {}
    for c in np.unique(C):
        m = C == c; t = T[m].reshape(-1, 3)
        g[mp.rgba(int(c))] = (t.astype(np.float32), np.arange(len(t)).reshape(-1, 3))
    return g


def save(mid, files, extra):
    d = os.path.join(SRC if mid in [f[0] for f in FAM] else OUT, mid); os.makedirs(d, exist_ok=True)
    info = {}
    for nm, (T, C) in files.items():
        write_glb(os.path.join(d, nm + ".glb"), groups(T, C), name=nm)
        p = T.reshape(-1, 3)
        info[nm] = {"file": nm + ".glb", "tris": int(len(T)), "min": p.min(0).round(1).tolist(), "max": p.max(0).round(1).tolist()}
    info.update(extra)
    json.dump(info, open(os.path.join(d, "_parts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    whole = np.concatenate([T.reshape(-1, 3) for T, _ in files.values()])
    print(mid, {k: v["tris"] for k, v in info.items() if isinstance(v, dict) and "tris" in v}, (whole.max(0) - whole.min(0)).round())


def main(core, cargo):
    B, _ = read(core)
    for mid, ids, cut in FAM:
        T0, C0 = tris(B, ids[0]); ref = origin(T0); data = {}
        for i in ids:
            T, C = tris(B, i); o = offset(T0, T); data[i] = (T - o, C)
        # 共通の判定は頂点で行う: 3 頂点ともほかの全台に（2mm 以内で）ある三角形は車体。
        #   三角形の割り方だけ違う所も頂点は同じなので車体に残り、アタッチメントに紛れない
        vt = {i: cKDTree(d[0].reshape(-1, 3)) for i, d in data.items()}
        files, att = {}, []
        for k, i in enumerate(ids):
            T, C = data[i]; m = np.ones(len(T), bool)
            for j in ids:
                if j != i: m &= (vt[j].query(T.reshape(-1, 3), distance_upper_bound=TOL)[0] < TOL).reshape(-1, 3).all(1)
            a = ~m
            if k == 0: files["body"] = (place(T[~a], ref), C[~a])
            files["att%d" % (k + 1)] = (place(T[a], ref), C[a]); att.append({"file": "att%d" % (k + 1), "src": "3D部品%d" % i})
        save(mid, files, {"attachments": att, "note": "core.dwg の 3D部品%s。body に att のどれか 1 つを重ねて表示する（att はどれも同じ座標で、アームの先に付いた形）。図面の形が全部 0 度で、まだ関節で動かない" % ",".join(map(str, ids))})
    for mid, i in SINGLE:
        T, C = tris(B, i); save(mid, {"body": (place(T, origin(T)), C)}, {"note": "core.dwg の 3D部品%d。1 つの形のまま（関節で動かない）" % i})
    B, _ = read(cargo)
    for i in range(1, 9):
        T, C = tris(B, i); save("cargo_crane%d" % i, {"body": (place(T, origin(T)), C)}, {"note": "cargo.dwg の 3D部品%d。クレーン付きトラック。1 つの形のまま（動かない）" % i})


if __name__ == "__main__":
    main(*sys.argv[1:3])
