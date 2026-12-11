# -*- coding: utf-8 -*-
"""Vögele SUPER 1800-5i（アスファルトフィニッシャ・クローラ式）を、データシートの側面図と正面図から組む。

  出どころ: DAM/kenki/work/paving_ref/Voegele_SUPER1800-5i_paver_JP.pdf（3 頁目「側面図と正面図」）
  ★この図は絵として描いてあり、縮尺が図・向きごとに違う（mm/pt で 23.5〜24.9）。
    だから**大きさは記入された数字を正**にし、絵からは形と部品の位置だけを取る。
    方眼の下敷き: DAM/kenki/work/S1800-5i/grid_{side,front}.png（tools/grid_views.py）
  ★標準スクリード AB 500（基本幅 2.55m）を付けた姿。スクリードの長さは型で変わる（図の注記）。

  座標: 原点 = 左右の履帯の真ん中・前後は履帯の真ん中・地面。+y = 前（ホッパの側）、+x = 右、z = 上。単位 mm。
    側面図は前を左に描いてある。図の「ホッパ前端からの距離 s」とは y = S0 - s。

  使い方:
    python tools/make_s1800.py models/VOEGELE_S1800-5i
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
TRACTOR_L = 4857.0       # ホッパ前端 → トラクタ後端（スクリードの前）
ROOF_L = 5630.0          # ホッパ前端 → 屋根の後端
ROOF_H = 3860.0          # 屋根の天端
ROOF_FOLD_H = 3100.0     # 屋根をたたんだ高さ（使わないが控え）
TRACK_L = 2830.0         # 履帯の前後の輪の芯々
GAUGE = 1910.0           # 履帯の芯々（左右）
SHOE = 300.0             # 履帯幅
WIDTH = 2550.0           # 車体幅（輸送幅）
HOPPER_W = 3290.0        # ホッパを開いた幅
SCREED_W = 2550.0        # AB 500 の基本幅
HOPPER_L = 2021.0        # ホッパ前端 → 車体の前面

# 図から読んだ位置（50mm 単位）
IDLER_S = 1050.0                     # 前の誘導輪の芯（s）
SPROCKET_S = IDLER_S + TRACK_L       # 後ろの起動輪の芯
TRACK_R = 300.0                      # 履帯の外の半径（図の高さ 600）
S0 = (IDLER_S + SPROCKET_S) / 2      # 原点（履帯の真ん中）の s
W2 = WIDTH / 2

# ---------------------------------------------------------------- 色
GREEN = (0.00, 0.58, 0.42, 1.0)      # Vögele の緑
GREY = (0.40, 0.38, 0.45, 1.0)       # 車体の濃い灰
LGREY = (0.70, 0.70, 0.70, 1.0)      # スクリード・オーガ
BLACK = (0.08, 0.08, 0.09, 1.0)      # 履帯・座席
YELLOW = (1.00, 0.90, 0.00, 1.0)     # 屋根


def bx(x0, x1, s0, s1, z0, z1):
    y0, y1 = S0 - s1, S0 - s0
    return hexa([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                 [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])


def side_quad(x0, x1, q):
    """側面図で 4 隅 q = [(s, z) 前下, 後下, 後上, 前上] の板を、x0〜x1 の厚みで押し出す"""
    p = [(S0 - s, z) for s, z in q]
    return hexa([[x0, p[0][0], p[0][1]], [x0, p[1][0], p[1][1]], [x1, p[1][0], p[1][1]], [x1, p[0][0], p[0][1]],
                 [x0, p[3][0], p[3][1]], [x0, p[2][0], p[2][1]], [x1, p[2][0], p[2][1]], [x1, p[3][0], p[3][1]]])


def both(fn, x0, x1, *a):
    return [fn(x0, x1, *a), fn(-x1, -x0, *a)]


# ================================================================ 部品
def make_tracks():
    """履帯 2 本（芯々 1,910・幅 300・前後の輪の芯々 2,830）。外の面に下転輪の枠（灰）"""
    blk, gry = [], []
    for sg in (1, -1):
        x0, x1 = sorted((sg * (GAUGE / 2 - SHOE / 2), sg * (GAUGE / 2 + SHOE / 2)))
        blk.append(bx(x0, x1, IDLER_S, SPROCKET_S, 0, 2 * TRACK_R))
        blk.append(cyl_x(x0, x1, S0 - IDLER_S, TRACK_R, TRACK_R))
        blk.append(cyl_x(x0, x1, S0 - SPROCKET_S, TRACK_R, TRACK_R))
        xo = sg * (GAUGE / 2 + SHOE / 2)
        f0, f1 = sorted((xo, xo + sg * 12))
        gry.append(bx(f0, f1, IDLER_S + 100, SPROCKET_S - 100, 130, 470))      # 転輪の枠
        gry.append(cyl_x(f0, f1, S0 - IDLER_S, TRACK_R, 170))                  # 誘導輪
        gry.append(cyl_x(f0, f1, S0 - SPROCKET_S, TRACK_R, 170))               # 起動輪
    return {BLACK: merge(blk), LGREY: merge(gry)}


def make_hopper():
    """ホッパ（上が開いた箱）。真ん中のコンベアの溝（灰）と左右の羽（緑）、前の押しローラ"""
    grn, gry, lg = [], [], []
    # 真ん中のコンベアの床（正面図 ±700）と前の箱（正面図 ±1,240・z 200〜560）
    gry.append(bx(-700, 700, 50, HOPPER_L + 60, 200, 600))
    gry.append(bx(-1240, 1240, 150, 400, 200, 560))
    # 押しローラ（前面図 z 400〜500 の 2 本。s 10〜150）
    for sg in (1, -1):
        r0, r1 = sorted((sg * 330, sg * 1230))
        lg.append(cyl_x(r0, r1, S0 - 80, 440, 70, 24))
    # 羽: 床・外の壁・前の壁。上は開けておく（合材を受ける）
    xo = HOPPER_W / 2
    # ★床と前の壁は外の壁の内側（xo − 25）で止める。外の壁と同じ面に重ねるとちらつく
    grn += both(bx, 700, xo - 25, 90, HOPPER_L + 60, 550, 610)                  # 床
    # 外の壁は天端が前 1,180 → 後ろ 1,940 へ上がる（側面図の羽の上端）
    grn += both(side_quad, xo - 25, xo, [(50, 550), (HOPPER_L + 60, 550), (HOPPER_L + 60, 1940), (50, 1180)])
    grn += both(bx, 700, xo - 25, 50, 90, 550, 1180)                            # 前の壁
    return {GREEN: merge(grn), GREY: merge(gry), LGREY: merge(lg)}


def make_tractor():
    """車体（緑）・台枠（灰）・ホッパの奥の隔壁・エンジンフード・排気筒"""
    grn, gry = [], []
    gry.append(bx(-1100, 1100, 150, 4400, 550, 800))                             # 台枠（履帯の上）
    # 隔壁（正面図の灰の台形）。★前面を車体の前面より 40mm 前へ。同じ面だとちらつく（2026-12-11）
    gry.append(bx(-W2, W2, HOPPER_L + 20, HOPPER_L + 130, 550, 1770))
    grn.append(bx(-W2, W2, HOPPER_L + 60, 4400, 800, 1700))                       # 車体
    # フード: 側面図で天端が s 2,100 の 2,050 → s 2,900 の 2,400 へ上がる
    grn.append(side_quad(-W2, W2, [(HOPPER_L + 60, 1700), (2900, 1700), (2900, 2400), (HOPPER_L + 60, 2050)]))
    # 排気筒。正面図で中央の少し左（図の −173〜−58）。★正面図は前から見た絵なので図の右＝機械の左。
    #   図の座標のまま入れて左右を取り違えた（2026-12-11）
    gry.append(bx(58, 173, 2290, 2490, 1770, 3530))
    return {GREEN: merge(grn), GREY: merge(gry)}


def make_platform():
    """運転台: 床・操作台・座席 2 つ・屋根と柱"""
    gry, blk, yel = [], [], []
    gry.append(bx(-W2, W2, 2900, 4650, 1700, 1800))                               # 床
    gry.append(bx(-W2, W2, 2900, 3300, 1800, 2550))                               # 前の操作台（W の札の箱）
    gry.append(bx(-1100, 1100, 3300, 3600, 1800, 2500))                           # 机
    gry.append(bx(-1100, -350, 3300, 3650, 2500, 2880))                           # 操作盤（正面図の右＝機械の左）
    for sg in (1, -1):                                                           # 座席（側面図 s 3,850〜4,300）
        x0, x1 = sorted((sg * 530, sg * 1000))
        blk.append(bx(x0, x1, 3850, 4250, 1800, 2550))
        blk.append(bx(x0, x1, 4150, 4300, 2550, 2970))
    # 屋根: 側面図で 下面 前 3,460 → 後ろ 3,710、天端 前 3,650 → 後ろ 3,860
    yel.append(side_quad(-W2, W2, [(2700, 3460), (ROOF_L, 3710), (ROOF_L, ROOF_H), (2700, 3650)]))
    for sg in (1, -1):
        x0, x1 = sorted((sg * 1200, sg * 1260))
        # 前の柱は斜め（側面図 操作台の上 s 3,250 の 2,500 → 屋根の下 s 2,950 の 3,500）
        gry.append(side_quad(x0, x1, [(3180, 2500), (3320, 2500), (3020, 3500), (2880, 3500)]))
        gry.append(bx(x0, x1, 4600, 4730, 1750, 3700))                            # 後ろの柱
    return {GREY: merge(gry), BLACK: merge(blk), YELLOW: merge(yel)}


def make_screed():
    """オーガとスクリード（AB 500・基本幅 2,550）、引きアーム、歩み板の手すり"""
    lg, gry = [], []
    lg.append(cyl_x(-SCREED_W / 2, SCREED_W / 2, S0 - 4610, 410, 230))          # オーガ（端板 φ460）
    lg.append(bx(-SCREED_W / 2, SCREED_W / 2, TRACTOR_L, 6200, 30, 1500))         # スクリード本体
    # 引きアーム（側面図: 前 s 2,400 の z 350〜600 → 後ろ s 4,857 の 1,150〜1,400）
    gry += both(side_quad, 1180, 1270, [(2400, 350), (TRACTOR_L, 1150), (TRACTOR_L, 1400), (2400, 600)])
    # 歩み板の手すり（側面図 s 5,330〜6,060・天端 2,680）。柱 2 本と横棒
    for sg in (1, -1):
        x0, x1 = sorted((sg * 1150, sg * 1190))
        for s in (5330, 6020):
            gry.append(bx(x0, x1, s, s + 40, 1500, 2680))
        gry.append(bx(x0, x1, 5330, 6060, 2640, 2680))
    return {LGREY: merge(lg), GREY: merge(gry)}


PARTS = {"tracks": make_tracks, "hopper": make_hopper, "tractor": make_tractor,
         "platform": make_platform, "screed": make_screed}


def build():
    return {k: f() for k, f in PARTS.items()}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/VOEGELE_S1800-5i"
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
        print("  %-10s 三角形 %5d  x %6.0f..%6.0f  y %6.0f..%6.0f  z %5.0f..%5.0f"
              % (name, nt, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    io.open(os.path.join(out, "_parts.json"), "w", encoding="utf-8",
            newline="\n").write(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    a = np.concatenate(allv)
    lo, hi = a.min(axis=0), a.max(axis=0)
    print("\n全体  長さ %.0f（ホッパ前端→スクリード後端）/ 幅 %.0f / 高さ %.0f"
          % (hi[1] - lo[1], hi[0] - lo[0], hi[2] - lo[2]))
    print("ホッパ前端→屋根後端 %.0f（図 %.0f）/ ホッパ前端→トラクタ後端 %.0f（図 %.0f）"
          % (S0 + 0 - (S0 - ROOF_L), ROOF_L, TRACTOR_L, TRACTOR_L))


if __name__ == "__main__":
    main()
