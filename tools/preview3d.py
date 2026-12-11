# -*- coding: utf-8 -*-
"""組んだ機械を斜めから描いた絵にする（人に見せる・自分で見る用）。

    python tools/preview3d.py <maker.py> <出力.png> [タイトル]

  maker.py は build() → {部品: {色: (頂点, 三角形)}} を持つこと。
  2 方向（前の左斜め上・後ろの右斜め上）を横に並べる。陰は面の向きで付ける。
"""
import importlib.util
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def load(path):
    spec = importlib.util.spec_from_file_location("maker", path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(m)
    return m


def render(tris, az, el, size=900):
    """az: 上から見て +y（前）から右回りの角度、el: 見下ろす角度。
       ★画素ごとに奥行きを比べる（奥から塗るだけだと大きい面の上に別の面が乗って割れて見え、
         面の抜けと見分けがつかなかった）"""
    a, e = math.radians(az), math.radians(el)
    eye = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    up = np.array([0, 0, 1.0])
    rt = np.cross(up, eye)
    rt /= np.linalg.norm(rt)
    upv = np.cross(eye, rt)
    light = np.array([0.4, 0.6, 0.9])
    light /= np.linalg.norm(light)
    V = np.array([v for v, _ in tris])                       # (n,3,3)
    C = np.array([c[:3] for _, c in tris])
    n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0])
    nn = np.linalg.norm(n, axis=1)
    keep = (nn > 0) & ((n @ eye) > 0)                        # 裏向きは描かない
    V, C, n, nn = V[keep], C[keep], n[keep], nn[keep]
    f = 0.45 + 0.55 * np.clip((n / nn[:, None]) @ light, 0, 1)
    col = (C * f[:, None] * 255).astype(np.uint8)
    X, Y, D = V @ rt, V @ upv, V @ eye                       # 画面の横・縦・手前向きの奥行き
    sc = (size - 60) / max(X.max() - X.min(), Y.max() - Y.min())
    cx, cy = (X.max() + X.min()) / 2, (Y.max() + Y.min()) / 2
    PX = size / 2 + (X - cx) * sc
    PY = size / 2 - (Y - cy) * sc
    zb = np.full((size, size), -np.inf)
    img = np.full((size, size, 3), (236, 240, 244), np.uint8)
    for i in range(len(PX)):
        x0, x1 = int(max(0, PX[i].min())), int(min(size - 1, PX[i].max())) + 1
        y0, y1 = int(max(0, PY[i].min())), int(min(size - 1, PY[i].max())) + 1
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        (ax, bx, cx_), (ay, by, cy_) = PX[i], PY[i]
        den = (by - cy_) * (ax - cx_) + (cx_ - bx) * (ay - cy_)
        if abs(den) < 1e-9:
            continue
        w0 = ((by - cy_) * (gx - cx_) + (cx_ - bx) * (gy - cy_)) / den
        w1 = ((cy_ - ay) * (gx - cx_) + (ax - cx_) * (gy - cy_)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        d = w0 * D[i, 0] + w1 * D[i, 1] + w2 * D[i, 2]
        sub = zb[y0:y1, x0:x1]
        m &= d > sub
        sub[m] = d[m]
        img[y0:y1, x0:x1][m] = col[i]
    return Image.fromarray(img)


def main():
    mk = load(sys.argv[1])
    out = sys.argv[2]
    title = sys.argv[3] if len(sys.argv) > 3 else ""
    tris = []
    for groups in mk.build().values():
        for col, (v, t) in groups.items():
            tris += [(v[k], col) for k in t]
    a = render(tris, -35, 25)                       # 前の左斜め上
    b = render(tris, 145, 25)                       # 後ろの右斜め上
    im = Image.new("RGB", (a.width * 2, a.height + 50), (255, 255, 255))
    im.paste(a, (0, 50))
    im.paste(b, (a.width, 50))
    dw = ImageDraw.Draw(im)
    try:
        f = ImageFont.truetype("meiryo.ttc", 26)
    except OSError:
        f = ImageFont.load_default()
    dw.text((12, 10), title + "   左: 前の左斜め上から / 右: 後ろの右斜め上から", fill=(0, 0, 0), font=f)
    im.save(out)
    print(out)


if __name__ == "__main__":
    main()
