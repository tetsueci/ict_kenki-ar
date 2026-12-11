# -*- coding: utf-8 -*-
"""住友建機 HA60W-11（アスファルトフィニッシャ・ホイール式）を、カタログの 3 面図から組む。

  出どころ: DAM/kenki/work/paving_ref/Sumitomo_HA60W-11_HA60C-11_paver.pdf（1 頁目左下の寸法図＋主要諸元表）
  ★図はベクトルで縮尺も正確（6,590・2,650・2,105・1,980 の 4 本とも 1pt = 50.31〜50.37mm）。
    方眼の下敷き: DAM/kenki/work/HA60W-11/grid_{front,side,rear}.png（tools/grid_views.py）
  ★正面図は前（ホッパ側）から見た絵なので、図の右＝機械の左。後面図は図の右＝機械の右。
  ★スクリードは縮めた姿（基本幅）。後面図の右へ伸びた姿（全幅 6,050）は作らない。
  ★モデルにメーカー名・型式名・ロゴは入れない（2026-12-11 AXIO さん）。

  座標: 原点 = 前輪と後輪の芯の真ん中・左右の真ん中・地面。+y = 前（ホッパの側）、+x = 右、z = 上。単位 mm。
    側面図は前を左に描いてある。図の「ホッパ前端からの距離 s」とは y = S0 - s。

  使い方:
    python tools/make_ha60w.py models/HA60W-11
"""
import io
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bt400 import write_glb, merge                       # noqa: E402
from make_r24 import hexa, cyl_x                              # noqa: E402

# ---------------------------------------------------------------- 諸元表・寸法図の数字
LENGTH = 6590.0          # 全長（ホッパ前端 → スクリード後端）
WIDTH = 2490.0           # 全幅（輸送時）
HEIGHT = 3865.0          # 全高
WHEELBASE = 2650.0       # ホイールベース
HOPPER_W = 3200.0        # ホッパを開いた幅（正面図）
F_TREAD = 2105.0         # 前輪の芯々（正面図）
R_TREAD = 1980.0         # 後輪の芯々（後面図）
F_D, F_W = 22 * 25.4, 14 * 25.4          # 前輪 22×14×16 ソリッド → φ559 × 356
R_D, R_W = 25 * 25.4 + 2 * 0.95 * 385, 385.0   # 後輪 14.00R25（385/95R25）→ φ1,367 × 385
SCREW_D = 330.0          # スクリュー直径

F_AX_S = 1015.0                      # 前輪の芯（寸法線 2,650 の始まり。図から）
R_AX_S = F_AX_S + WHEELBASE          # 後輪の芯
S0 = (F_AX_S + R_AX_S) / 2
W2 = WIDTH / 2

# ---------------------------------------------------------------- 色
YELLOW = (1.00, 0.84, 0.00, 1.0)
GREY = (0.32, 0.32, 0.34, 1.0)
LGREY = (0.62, 0.62, 0.64, 1.0)
BLACK = (0.07, 0.07, 0.07, 1.0)


def bx(x0, x1, s0, s1, z0, z1):
    y0, y1 = S0 - s1, S0 - s0
    return hexa([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                 [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])


def side_quad(x0, x1, q):
    """側面図で 4 隅 q = [(s, z) 前下, 後下, 後上, 前上] の板を x0〜x1 の厚みで押し出す"""
    p = [(S0 - s, z) for s, z in q]
    return hexa([[x0, p[0][0], p[0][1]], [x0, p[1][0], p[1][1]], [x1, p[1][0], p[1][1]], [x1, p[0][0], p[0][1]],
                 [x0, p[3][0], p[3][1]], [x0, p[2][0], p[2][1]], [x1, p[2][0], p[2][1]], [x1, p[3][0], p[3][1]]])


def both(fn, x0, x1, *a):
    return [fn(x0, x1, *a), fn(-x1, -x0, *a)]


# ================================================================ 部品
def make_wheels():
    """前輪（ソリッド φ559×356）・後輪（φ1,367×385）と車軸。外の面に灰のハブ"""
    blk, gry = [], []
    for sg in (1, -1):
        for tread, d, w, s in ((F_TREAD, F_D, F_W, F_AX_S), (R_TREAD, R_D, R_W, R_AX_S)):
            x0, x1 = sorted((sg * (tread / 2 - w / 2), sg * (tread / 2 + w / 2)))
            blk.append(cyl_x(x0, x1, S0 - s, d / 2, d / 2))
            xo = sg * (tread / 2 + w / 2)
            h0, h1 = sorted((xo, xo + sg * 10))
            gry.append(cyl_x(h0, h1, S0 - s, d / 2, d * 0.22, 24))       # ハブ
    gry.append(cyl_x(-F_TREAD / 2, F_TREAD / 2, S0 - F_AX_S, F_D / 2, 90, 16))   # 前の車軸
    gry.append(cyl_x(-R_TREAD / 2, R_TREAD / 2, S0 - R_AX_S, R_D / 2, 120, 16))  # 後の車軸
    return {BLACK: merge(blk), LGREY: merge(gry)}


def make_hopper():
    """ホッパ（上が開いた箱）と前のバンパ。羽の外の壁は黄、床と前の壁は灰（正面図）"""
    yel, gry = [], []
    gry.append(bx(-W2, W2, 0, 160, 250, 650))                                   # バンパ（側面図 s 0〜160）
    gry.append(bx(-450, 450, 100, 2060, 300, 600))                              # コンベアの床（正面図 ±450）
    xo = HOPPER_W / 2
    # ★床と前の壁は外の壁の内側（xo − 25）で止める。外の壁と同じ面に重ねるとちらつく
    gry += both(bx, 450, xo - 25, 180, 2060, 550, 620)                          # 羽の床
    gry += both(bx, 450, xo - 25, 140, 180, 550, 1160)                          # 羽の前の壁
    # 羽の外の壁: 側面図で天端が s 200 の 1,190 → s 1,950 の 1,810 へ上がる
    yel += both(side_quad, xo - 25, xo, [(140, 550), (2060, 550), (2060, 1810), (140, 1160)])
    return {YELLOW: merge(yel), GREY: merge(gry)}


def make_body():
    """台枠・隔壁・車体（黄）・エンジンの箱。後輪の上は弧を残して開ける"""
    yel, gry = [], []
    gry.append(bx(-790, 790, 100, 4700, 250, 1100))                              # 台枠（後輪の内側 ±797 まで）
    gry.append(bx(-W2, W2, 2010, 2100, 550, 1800))                               # ホッパの奥の隔壁
    yel.append(bx(-W2, W2, 2100, 2900, 1000, 1800))                             # 後輪より前の車体
    # 後輪（天端 1,367）の上の帯。側面図で黄の下端は前 1,000 → 後輪の上で 1,450
    yel.append(bx(-W2, W2, 2900, 4700, 1420, 1800))
    yel.append(bx(-W2, W2, 2100, 3460, 1800, 2210))                              # エンジンの箱（天端 2,210）
    yel.append(bx(-700, 700, 2450, 3000, 2210, 2290))                            # 上の段
    return {YELLOW: merge(yel), GREY: merge(gry)}


def make_platform():
    """運転台: 床・操作台の箱・座席 2 つ・屋根と柱・ミラー"""
    gry, blk = [], []
    gry.append(bx(-W2, W2, 3460, 4800, 1800, 1950))                             # 床
    gry.append(bx(-W2, W2, 3460, 4300, 1950, 2450))                             # 操作台（側面図の濃い箱）
    for sg in (1, -1):                                                          # 座席（正面図・後面図 ±570〜±1,050）
        x0, x1 = sorted((sg * 570, sg * 1050))
        blk.append(bx(x0, x1, 4300, 4650, 1950, 2500))
        blk.append(bx(x0, x1, 4550, 4650, 2500, 2900))
    # 屋根（正面図 ±1,180、側面図 s 2,740〜5,160・天端 3,865・厚み約 215）
    gry.append(bx(-1180, 1180, 2740, 5160, 3650, HEIGHT))
    for sg in (1, -1):
        x0, x1 = sorted((sg * 1060, sg * 1140))
        gry.append(bx(x0, x1, 3000, 3150, 2200, 3660))                          # 前の柱（エンジンの箱に立つ）
        # 後ろの柱は斜め（側面図 下 s 4,650〜4,800 の 1,950 → 上 s 4,900〜5,050 の 3,660）
        gry.append(side_quad(x0, x1, [(4650, 1950), (4800, 1950), (5050, 3660), (4900, 3660)]))
        # ミラー（正面図 ±1,430〜±1,560・z 3,050〜3,350）と腕
        m0, m1 = sorted((sg * 1430, sg * 1560))
        blk.append(bx(m0, m1, 2950, 2980, 3050, 3350))
        a0, a1 = sorted((sg * 1100, sg * 1430))
        blk.append(bx(a0, a1, 2955, 2975, 3230, 3260))
        b0, b1 = sorted((sg * 1100, sg * 1140))
        blk.append(bx(b0, b1, 2955, 3005, 3230, 3260))                          # 腕を柱へつなぐ
    return {GREY: merge(gry), BLACK: merge(blk)}


def make_screed():
    """スクリュー（φ330）とスクリード（縮めた姿・幅 2,490）、歩み板の手すり"""
    lg, gry = [], []
    lg.append(cyl_x(-W2, W2, S0 - 4750, SCREW_D / 2, SCREW_D / 2))              # スクリュー
    lg.append(bx(-W2, W2, 4900, LENGTH, 50, 1250))                               # スクリード
    for sg in (1, -1):                                                           # 手すり（側面図 s 5,550〜6,000・天端 2,100）
        x0, x1 = sorted((sg * 1150, sg * 1190))
        for s in (5550, 5960):
            gry.append(bx(x0, x1, s, s + 40, 1250, 2100))
        gry.append(bx(x0, x1, 5550, 6000, 2060, 2100))
    return {LGREY: merge(lg), GREY: merge(gry)}


PARTS = {"wheels": make_wheels, "hopper": make_hopper, "body": make_body,
         "platform": make_platform, "screed": make_screed}


def build():
    return {k: f() for k, f in PARTS.items()}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/HA60W-11"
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
    print("\n全体  全長 %.0f（諸元 %.0f）/ 幅 %.0f（ホッパ開き %.0f・ミラー込み）/ 全高 %.0f（諸元 %.0f）"
          % (hi[1] - lo[1], LENGTH, hi[0] - lo[0], HOPPER_W, hi[2] - lo[2], HEIGHT))


if __name__ == "__main__":
    main()
