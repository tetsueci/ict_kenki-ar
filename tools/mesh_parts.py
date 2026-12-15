# -*- coding: utf-8 -*-
"""CAD の STLOUT で割った部品（DAM/kenki/work/<…>/mesh*/、make_mesh.lsp の出力）を読む共通の道具。

  read(mesh_dir) → [(名前, 頂点(m・図面の座標), 三角形, ACI, 外のブロック名, 種類)]
  ★STLOUT は座標を 0 以上へずらすので、CAD の外接箱の真ん中で戻す。
  ★_bbox.txt は CAD が書いた文字コード（UTF-8 のことも CP932 のこともある）。
"""
import io
import os

import numpy as np

# ACI → RGB（使う色だけ。図面の色をそのまま AR に出す）
ACI = {1: (0.85, 0.12, 0.10), 2: (0.95, 0.85, 0.10), 3: (0.20, 0.70, 0.25), 4: (0.15, 0.75, 0.80),
       5: (0.15, 0.30, 0.85), 6: (0.80, 0.20, 0.80), 7: (0.92, 0.93, 0.94), 8: (0.50, 0.50, 0.50),
       9: (0.75, 0.75, 0.75), 250: (0.20, 0.20, 0.20), 251: (0.31, 0.31, 0.31), 252: (0.41, 0.41, 0.41),
       253: (0.51, 0.51, 0.51), 254: (0.68, 0.68, 0.68), 255: (0.92, 0.92, 0.92)}


def text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp932"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", "replace")


def read_stl(path):
    V = []
    for ln in io.open(path, encoding="ascii", errors="replace"):
        a = ln.split()
        if a and a[0] == "vertex":
            V.append([float(a[1]), float(a[2]), float(a[3])])
    v = np.array(V, dtype=float).reshape(-1, 3)
    return v, np.arange(len(v)).reshape(-1, 3)


def weld(v, t, tol=5):
    key = np.round(v, tol)
    uq, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    tt = inv[t]
    keep = (tt[:, 0] != tt[:, 1]) & (tt[:, 1] != tt[:, 2]) & (tt[:, 2] != tt[:, 0])
    return uq, tt[keep]


def read(mesh_dir):
    out = []
    for ln in text(os.path.join(mesh_dir, "_bbox.txt")).splitlines():
        if not ln or ln.startswith("#"):
            continue
        a = ln.split("\t")
        lo = np.array([float(x) for x in a[1:4]])
        hi = np.array([float(x) for x in a[4:7]])
        p = os.path.join(mesh_dir, a[0] + ".stl")
        if not os.path.exists(p):
            continue
        v, t = read_stl(p)
        if len(v) == 0:
            continue
        v = v + ((lo + hi) / 2 - (v.min(axis=0) + v.max(axis=0)) / 2)
        out.append((a[0], v, t, int(a[7]), a[10] if len(a) > 10 else "", a[9]))
    return out


def aci_rgb(n):
    """AutoCAD の色番号 → RGB（0〜1）。1〜9・250〜255 は表、10〜249 は色相と明るさの規則で作る"""
    if n in ACI:
        return ACI[n]
    if 10 <= n <= 249:
        import colorsys
        h = ((n // 10) - 1) * 15 / 360.0
        k = n % 10
        val = [1.0, 1.0, 0.8, 0.8, 0.6, 0.6, 0.5, 0.5, 0.3, 0.3][k]
        sat = 1.0 if k % 2 == 0 else 0.5
        return colorsys.hsv_to_rgb(h, sat, val)
    return (0.6, 0.6, 0.6)


def rgba(aci):
    return tuple(aci_rgb(aci)) + (1.0,)
