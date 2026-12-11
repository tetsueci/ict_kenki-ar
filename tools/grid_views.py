# -*- coding: utf-8 -*-
"""カタログの外形図に mm の方眼を重ねて描く（形を読むための下敷き）。

  ★目で寸法を読まない。図はベクトルなので、寸法線から縮尺を出して
    図の上に mm の方眼を引き、部品の位置をその方眼で読む。

    python tools/grid_views.py <views.json> <出力フォルダ>

  views.json の形:
    {"pdf": "...pdf", "page": 0, "mm_per_pt": 33.735,
     "views": {"side": {"clip": [x0, y0, x1, y1],        # pt
                        "origin": [x, y],               # pt。ここが (0, 0) mm
                        "h_sign": 1}}}                  # 右へ + なら 1
"""
import io
import json
import os
import sys

import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont


def main():
    cfg = json.load(io.open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    doc = fitz.open(cfg["pdf"])
    pg = doc[cfg.get("page", 0)]
    k = float(cfg["mm_per_pt"])
    dpi = 600
    s = dpi / 72.0                                   # px / pt
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for name, v in cfg["views"].items():
        x0, y0, x1, y1 = v["clip"]
        ox, oy = v["origin"]
        hs = v.get("h_sign", 1)
        # ★図によっては縦と横で縮尺が違う（絵として描いた図）。view ごとに上書きできる
        kh = float(v.get("mm_per_pt_h", k))
        kv = float(v.get("mm_per_pt_v", k))
        pix = pg.get_pixmap(dpi=dpi, clip=fitz.Rect(x0, y0, x1, y1))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        dw = ImageDraw.Draw(im, "RGBA")

        def px(mm_h, mm_v):
            return ((ox + hs * mm_h / kh - x0) * s, (oy - mm_v / kv - y0) * s)

        # 範囲（mm）
        h_lo = min(hs * (x0 - ox), hs * (x1 - ox)) * kh
        h_hi = max(hs * (x0 - ox), hs * (x1 - ox)) * kh
        v_lo, v_hi = (oy - y1) * kv, (oy - y0) * kv
        step = 100
        for m in range(int(h_lo // step) * step, int(h_hi) + step, step):
            a = px(m, 0)[0]
            strong = m % 500 == 0
            dw.line([(a, 0), (a, im.height)],
                    fill=(220, 0, 0, 150) if strong else (0, 120, 255, 60), width=2 if strong else 1)
            if strong:
                dw.text((a + 3, 3), str(m), fill=(220, 0, 0, 255), font=font)
        for m in range(int(v_lo // step) * step, int(v_hi) + step, step):
            b = px(0, m)[1]
            strong = m % 500 == 0
            dw.line([(0, b), (im.width, b)],
                    fill=(220, 0, 0, 150) if strong else (0, 120, 255, 60), width=2 if strong else 1)
            if strong:
                dw.text((3, b - 26), str(m), fill=(220, 0, 0, 255), font=font)
        p = os.path.join(out, "grid_%s.png" % name)
        im.save(p)
        print(p, im.size)


if __name__ == "__main__":
    main()
