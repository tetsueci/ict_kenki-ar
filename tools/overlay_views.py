# -*- coding: utf-8 -*-
"""組んだモデルを、カタログの外形図に重ねて描く（ずれを目で見るため）。

  ★数字（全長・全高）が合っても、部品の位置が図と違うことはある。
    だから図そのものに重ねて見る。

    python tools/overlay_views.py <views.json> <maker.py> <出力フォルダ>

  maker.py は build() → {部品: {色: (頂点, 三角形)}} と S0（y = S0 - s）を持つこと。
  views.json は tools/grid_views.py と同じもの。図の向きは決め打ち:
    side  … 左側から見た立面（前が左）。横 = S0 - y、奥行き = x（+x が奥）
    front … 前から見る。横 = -x、奥行き = y（+y が手前）
    rear  … 後ろから見る。横 = +x、奥行き = y（-y が手前）
"""
import importlib.util
import io
import json
import os
import sys

import numpy as np
import pymupdf as fitz
from PIL import Image, ImageDraw


def load(path):
    spec = importlib.util.spec_from_file_location("maker", path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(m)
    return m


def project(view, v, s0):
    """図の向きごとの投影 → (横, 縦, 手前ほど大きい奥行き)。views.json の "proj" で選ぶ（無ければ図の名前）
         side   左側から見た立面（前が左）。横 = s0 - y
         side_r 右側から見た立面（前が右）。横 = y + s0（このとき maker は y = s - s0 で組む）
         top_r  上から（前が右・機械の左が上）。横 = y + s0、縦 = -x
         front  前から。横 = -x
         rear   後ろから。横 = +x"""
    if view == "side":
        return S(s0 - v[:, 1]), v[:, 2], -v[:, 0]
    if view == "side_r":
        return v[:, 1] + s0, v[:, 2], v[:, 0]
    if view == "top_r":
        return v[:, 1] + s0, -v[:, 0], v[:, 2]
    if view == "front":
        return -v[:, 0], v[:, 2], v[:, 1]
    return v[:, 0], v[:, 2], -v[:, 1]


def S(a):
    return a


def main():
    cfg = json.load(io.open(sys.argv[1], encoding="utf-8"))
    mk = load(sys.argv[2])
    out = sys.argv[3]
    os.makedirs(out, exist_ok=True)
    parts = mk.build()
    tris = []                                    # (頂点3, 色)
    for groups in parts.values():
        for col, (v, t) in groups.items():
            for tri in t:
                tris.append((v[tri], col))
    pg = fitz.open(cfg["pdf"])[cfg.get("page", 0)]
    k = float(cfg["mm_per_pt"])
    dpi = 600
    sc = dpi / 72.0
    light = np.array([0.3, -0.5, 0.8])
    light /= np.linalg.norm(light)
    for name, vw in cfg["views"].items():
        x0, y0, x1, y1 = vw["clip"]
        ox, oy = vw["origin"]
        kh = float(vw.get("mm_per_pt_h", k))
        kv = float(vw.get("mm_per_pt_v", k))
        pix = pg.get_pixmap(dpi=dpi, clip=fitz.Rect(x0, y0, x1, y1))
        base = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("RGBA")
        lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        dw = ImageDraw.Draw(lay)
        items = []
        for p3, col in tris:
            h, z, d = project(vw.get("proj", name), p3, mk.S0)
            n = np.cross(p3[1] - p3[0], p3[2] - p3[0])
            nn = np.linalg.norm(n)
            if nn == 0:
                continue
            f = 0.55 + 0.45 * abs(float(np.dot(n / nn, light)))
            pts = [((ox + hh / kh - x0) * sc, (oy - zz / kv - y0) * sc) for hh, zz in zip(h, z)]
            items.append((float(d.mean()), pts, tuple(int(255 * c * f) for c in col[:3])))
        items.sort(key=lambda r: r[0])           # 奥から
        for _, pts, c in items:
            dw.polygon(pts, fill=c + (255,))
        lay.putalpha(lay.getchannel("A").point(lambda a: 120 if a else 0))
        im = Image.alpha_composite(base, lay)
        # 図の線をもう一度上に（重ねても図の線が見えるように）
        # ★線とみなすのは「ほぼ黒」だけ。明るさで切るとカラーの図の濃い緑まで黒く塗った
        rgb = np.asarray(base.convert("RGB")).astype(int)
        ink = Image.fromarray(((rgb.max(axis=2) < 70) * 255).astype(np.uint8), "L")
        black = Image.new("RGBA", base.size, (0, 0, 0, 255))
        im.paste(black, (0, 0), ink)
        p = os.path.join(out, "overlay_%s.png" % name)
        im.convert("RGB").save(p)
        print(p)


if __name__ == "__main__":
    main()
