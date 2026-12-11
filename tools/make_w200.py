# -*- coding: utf-8 -*-
"""Wirtgen W 200 Fi（路面切削機・クローラ 4 本）を、カタログの側面図と上面図から組む。

  出どころ: DAM/kenki/work/paving_ref/Wirtgen_W200Fi_cold_milling_JP.pdf（38 頁「側面図／上面図」）
  ★図は絵として描いてあり縮尺が少しずつ違う（49.2〜50.8mm/pt）。大きさは記入された数字を正にし、
    絵からは形と部品の位置を取る。方眼の下敷き: DAM/kenki/work/W200Fi/grid_{side,top}.png
  ★側面図は【右が前】（積込みコンベヤが前）。機械の右側から見た絵。
  ★切削幅 FB 2,000 の姿（このとき機械幅 A = 2,500）。コンベヤは標準の姿（先端 14,700・高さ 4,800）。
  ★モデルにメーカー名・型式名・ロゴは入れない（2026-12-11 AXIO さん）。

  座標: 原点 = 前後の履帯の芯の真ん中・左右の真ん中・地面。+y = 前（コンベヤの側）、+x = 右、z = 上。単位 mm。
    図の「後端からの距離 s」とは y = s - S0（この機械は s が前へ増える）。

  使い方:
    python tools/make_w200.py models/W200Fi
"""
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bt400 import write_glb, merge                       # noqa: E402
from make_r24 import hexa, cyl_x, cyl_z                       # noqa: E402

# ---------------------------------------------------------------- 記入された数字
DRUM_S = 3700.0          # 後端 → 切削ドラムの芯
R_TRACK_S = DRUM_S - 2050.0          # 後ろの履帯の芯
F_TRACK_S = DRUM_S + 2650.0          # 前の履帯の芯
R_TRACK_HALF = 810.0     # 後ろの履帯の芯 → 後端
F_TRACK_HALF = 800.0     # 前の履帯の芯 → 前端
HEIGHT_ROOF = 3900.0     # 屋根の天端
HEIGHT_BODY = 3000.0     # 車体の天端（輸送ポジション）
CONV_HINGE_S = 8450.0    # 後端 → コンベヤの付け根
CONV_TIP_S = 14700.0     # 後端 → コンベヤの先端（標準の姿）
CONV_TIP_Z = 4800.0      # コンベヤの先端の高さ
CONV_W = 1400.0          # コンベヤの幅（枠）
WIDTH = 2500.0           # 機械幅 A（FB 2,000 のとき）
DRUM_W = 2000.0          # 切削幅 FB

# 図から読んだもの（50mm 単位）
TRACK_GAUGE = 1660.0     # 履帯の芯々（上面図 ±830）
TRACK_W = 300.0
TRACK_H = 580.0
DRUM_D = 1000.0

S0 = (R_TRACK_S + F_TRACK_S) / 2
W2 = WIDTH / 2

# ---------------------------------------------------------------- 色
CREAM = (0.92, 0.89, 0.80, 1.0)
GREY = (0.30, 0.30, 0.32, 1.0)
LGREY = (0.58, 0.58, 0.60, 1.0)
BLACK = (0.07, 0.07, 0.07, 1.0)
RED = (0.85, 0.10, 0.08, 1.0)
GLASS = (0.62, 0.72, 0.80, 1.0)


def bx(x0, x1, s0, s1, z0, z1):
    y0, y1 = s0 - S0, s1 - S0
    return hexa([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                 [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])


def side_quad(x0, x1, q):
    """側面図で 4 隅 q = [(s, z) 下の端 A, 下の端 B, 上の端 B, 上の端 A] の板を x0〜x1 の厚みで押し出す"""
    p = [(s - S0, z) for s, z in q]
    return hexa([[x0, p[0][0], p[0][1]], [x0, p[1][0], p[1][1]], [x1, p[1][0], p[1][1]], [x1, p[0][0], p[0][1]],
                 [x0, p[3][0], p[3][1]], [x0, p[2][0], p[2][1]], [x1, p[2][0], p[2][1]], [x1, p[3][0], p[3][1]]])


def both(fn, x0, x1, *a):
    return [fn(x0, x1, *a), fn(-x1, -x0, *a)]


# ================================================================ 部品
def make_tracks():
    """履帯 4 本（長さ 後 1,620・前 1,600、幅 300、高さ 580）と、車体を持ち上げる脚 4 本、赤い覆い"""
    blk, gry, red = [], [], []
    r = TRACK_H / 2
    for sc, half in ((R_TRACK_S, R_TRACK_HALF), (F_TRACK_S, F_TRACK_HALF)):
        for sg in (1, -1):
            x0, x1 = sorted((sg * (TRACK_GAUGE / 2 - TRACK_W / 2), sg * (TRACK_GAUGE / 2 + TRACK_W / 2)))
            blk.append(bx(x0, x1, sc - half + r, sc + half - r, 0, TRACK_H))
            blk.append(cyl_x(x0, x1, sc - half + r - S0, r, r))
            blk.append(cyl_x(x0, x1, sc + half - r - S0, r, r))
            red.append(bx(x0 - 20, x1 + 20, sc - half + 60, sc + half - 60, TRACK_H, TRACK_H + 120))   # 覆い
            gry.append(cyl_z(sg * TRACK_GAUGE / 2, sc - S0, TRACK_H + 120, 1150, 130))                 # 脚
    return {BLACK: merge(blk), GREY: merge(gry), RED: merge(red)}


def make_body():
    """台枠・後ろのエンジン部・ドラムの箱・前の車体（前へ細くなる）"""
    crm, gry = [], []
    gry.append(bx(-1100, 1100, 300, 7300, 1000, 1150))                          # 台枠（脚の上）
    # 後ろのエンジン部（側面図 s 190〜2,835 天端 3,000、そこから s 3,130 で 2,245 へ下がる）
    crm.append(bx(-W2, W2, 190, 2835, 1150, HEIGHT_BODY))
    crm.append(side_quad(-W2, W2, [(2835, 1150), (3130, 1150), (3130, 2245), (2835, HEIGHT_BODY)]))
    gry.append(bx(-W2, W2, 190, 800, 850, 1150))                                # 後ろの下（濃い灰）
    gry.append(bx(-150, 150, 0, 190, 2750, 2950))                               # 後端の突起（灯火の腕。寸法の起点）
    # 切削ドラムの箱（切削幅 2,000 ＋側板）と、ドラム
    gry.append(bx(-1150, 1150, 2900, 4600, 50, 1000))
    # 前の車体: 上面図で ±1,100（s 5,190）→ ±600（s 7,365）、側面図で天端 2,990 → 2,360
    sA, sB = 5190.0, 7365.0
    yA, yB = sA - S0, sB - S0
    crm.append(hexa([[-1100, yA, 1150], [1100, yA, 1150], [600, yB, 1150], [-600, yB, 1150],
                     [-1100, yA, 2990], [1100, yA, 2990], [600, yB, 2360], [-600, yB, 2360]]))
    return {CREAM: merge(crm), GREY: merge(gry)}


def make_platform():
    """運転台: 床・操作台・窓・屋根と柱"""
    gry, gl = [], []
    gry.append(bx(-W2, W2, 3130, 5200, 1150, 1650))                              # 床（ドラムの箱の上）
    gry.append(bx(-1000, 1000, 3300, 3600, 1650, 2500))                          # 操作台
    # 窓（側面図 s 3,300〜5,100・z 1,800〜2,800、前は s 5,080〜5,100）
    gl += both(bx, 1110, 1125, 3300, 5100, 1800, 2800)    # ★柱（±1,100〜±1,180）の内面と同じ面にしない
    gl.append(bx(-1100, 1100, 5080, 5100, 1800, 2800))
    # 柱 4 本（窓の枠を兼ねる）と屋根（側面図 s 3,160〜5,280・天端 3,900）
    for sg in (1, -1):
        x0, x1 = sorted((sg * 1100, sg * 1180))
        for s in (3300, 5100):
            gry.append(bx(x0, x1, s - 40, s + 40, 1650, 3820))
    gry.append(bx(-W2, W2, 3160, 5280, 3820, HEIGHT_ROOF))
    return {GREY: merge(gry), GLASS: merge(gl)}


def make_conveyor():
    """積込みコンベヤ（付け根 s 8,450 → 先端 s 14,700・高さ 4,800）と付け根の箱"""
    gry = [bx(-700, 700, 7200, 8450, 1000, 2400)]                                # 付け根の箱（前の車体・台枠に掛ける）
    # コンベヤ本体（厚み約 500）。下の端は付け根の箱の中から
    gry.append(side_quad(-CONV_W / 2, CONV_W / 2,
                         [(8000, 1300), (CONV_TIP_S, CONV_TIP_Z - 550), (CONV_TIP_S, CONV_TIP_Z), (8000, 1850)]))
    return {GREY: merge(gry)}


PARTS = {"tracks": make_tracks, "body": make_body, "platform": make_platform,
         "conveyor": make_conveyor}


def build():
    return {k: f() for k, f in PARTS.items()}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/W200Fi"
    os.makedirs(out, exist_ok=True)
    index, allv = {}, []
    for name, groups in build().items():
        write_glb(os.path.join(out, name + ".glb"), groups, name=name)
        v = np.concatenate([g[0] for g in groups.values()])
        nt = sum(len(g[1]) for g in groups.values())
        allv.append(v)
        lo, hi = v.min(axis=0), v.max(axis=0)
        index[name] = {"file": name + ".glb", "tris": int(nt),
                       "min": [round(float(x), 1) for x in lo], "max": [round(float(x), 1) for x in hi]}
        print("  %-9s 三角形 %5d  x %6.0f..%6.0f  y %6.0f..%6.0f  z %5.0f..%5.0f"
              % (name, nt, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    io.open(os.path.join(out, "_parts.json"), "w", encoding="utf-8",
            newline="\n").write(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    a = np.concatenate(allv)
    lo, hi = a.min(axis=0), a.max(axis=0)
    print("\n全体  後端→コンベヤ先端 %.0f（図 %.0f）/ 幅 %.0f（A %.0f）/ 高さ %.0f（コンベヤ %.0f・屋根 %.0f）"
          % (hi[1] - lo[1] + 0, CONV_TIP_S, hi[0] - lo[0], WIDTH, hi[2] - lo[2], CONV_TIP_Z, HEIGHT_ROOF))


if __name__ == "__main__":
    main()
