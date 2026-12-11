# -*- coding: utf-8 -*-
"""酒井重工業 R2-4（マカダムローラ）を、カタログの 3 面図から組む。

  出どころ: DAM/kenki/work/paving_ref/Sakai_R2-4_macadam_2024.pdf（1 頁目右上の 3 面図＋概略仕様）
  ★図はベクトル。寸法線から縮尺を出すと 3 つの図とも 1pt = 33.735mm
    （810＝24.01pt・3,400＝100.79pt・550＝16.30pt がそろって一致）。
    方眼を重ねた下敷き: DAM/kenki/work/R2-4/grid_{front,side,rear}.png（tools/grid_views.py）
  ★諸元（概略仕様の表）で決まる数字はそのまま使う。図から読んだ数字は 50mm 単位。

  座標: 原点 = 前後の車軸の真ん中・地面、+y = 前（2 本ロールの側）、+x = 右、z = 上。単位 mm。
    側面図は前を左に描いてある。図の「前端からの距離 s」とは y = 2510 - s。

  使い方:
    python tools/make_r24.py models/SAKAI_R2-4
"""
import io
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bt400 import write_glb, merge, signed_volume          # noqa: E402

# ---------------------------------------------------------------- 諸元（表）
LENGTH = 5020.0          # 全長
WIDTH = 2100.0           # 全幅（締固め幅も 2,100）
HEIGHT = 3060.0          # 全高（キャノピ）
WHEELBASE = 3400.0       # 軸距
ROLL_D = 1620.0          # ロール径（前後とも）
FRONT_ROLL_W = 550.0     # 前ロール幅 × 2 本
FRONT_GAP = 1000.0       # 前ロールの間（正面図 550 / 1000 / 550）
REAR_ROLL_W = 1100.0     # 後ロール幅 × 1 本
CLEARANCE = 340.0        # 最低地上高

R = ROLL_D / 2
AX_F, AX_R = WHEELBASE / 2, -WHEELBASE / 2
S0 = LENGTH / 2          # s（前端からの距離）→ y = S0 - s

# ---------------------------------------------------------------- 色
YELLOW = (0.98, 0.76, 0.05, 1.0)     # 酒井の黄
STEEL = (0.55, 0.56, 0.57, 1.0)      # ロールの鉄
DARK = (0.18, 0.18, 0.19, 1.0)       # 床・下回り
BLACK = (0.06, 0.06, 0.06, 1.0)      # 座席・ハンドル・ミラー
GLASS = (0.85, 0.85, 0.80, 1.0)      # 灯火

_BOX_T = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4],
                   [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]],
                  dtype=np.int64)


def outward(v, t):
    """閉じた凸の立体 1 つぶん。符号付き体積が負なら面を裏返す（外向きにそろえる）"""
    if signed_volume(v - v.mean(axis=0), t) < 0:
        t = t[:, ::-1].copy()
    return v, t


def hexa(p):
    """8 隅（下 4・上 4、同じ回り順）の六面体"""
    return outward(np.array(p, dtype=np.float64), _BOX_T.copy())


def bx(x0, x1, s0, s1, z0, z1):
    """図の読み（x, 前端からの s, z）でそのまま書く箱"""
    y0, y1 = S0 - s1, S0 - s0
    return hexa([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                 [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])


def slope(x0, x1, s0, s1, z0, ztop0, ztop1):
    """上面が前後で傾いた箱（s0 側の天端 ztop0、s1 側 ztop1）"""
    y0, y1 = S0 - s1, S0 - s0
    return hexa([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                 [x0, y0, ztop1], [x1, y0, ztop1], [x1, y1, ztop0], [x0, y1, ztop0]])


def cyl_x(x0, x1, yc, zc, r, n=48):
    """x 向きの円柱（ロール）"""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ring = np.stack([np.cos(a) * r + yc, np.sin(a) * r + zc], axis=1)
    v = np.concatenate([np.c_[np.full(n, x0), ring], np.c_[np.full(n, x1), ring],
                        [[x0, yc, zc], [x1, yc, zc]]])
    t = []
    for i in range(n):
        j = (i + 1) % n
        t += [[i, j, n + j], [i, n + j, n + i]]          # 側面
        t += [[2 * n, j, i], [2 * n + 1, n + i, n + j]]  # 端の円板
    return outward(v, np.array(t, dtype=np.int64))


def cyl_z(xc, yc, z0, z1, r, n=24):
    """鉛直の円柱（柱・ハンドル）"""
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ring = np.stack([np.cos(a) * r + xc, np.sin(a) * r + yc], axis=1)
    v = np.concatenate([np.c_[ring, np.full(n, z0)], np.c_[ring, np.full(n, z1)],
                        [[xc, yc, z0], [xc, yc, z1]]])
    t = []
    for i in range(n):
        j = (i + 1) % n
        t += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    return outward(v, np.array(t, dtype=np.int64))


def both(fn, *a):
    """左右対称に 2 つ（x を反転して作る）"""
    x0, x1 = a[0], a[1]
    return [fn(x0, x1, *a[2:]), fn(-x1, -x0, *a[2:])]


# ================================================================ 部品
def make_front_rolls():
    """前ロール 2 本（φ1,620 × 550）。外側の面にハブ（側面図の輪 φ約 500）"""
    xi = FRONT_GAP / 2
    xo = xi + FRONT_ROLL_W
    steel = [cyl_x(xi, xo, AX_F, R, R), cyl_x(-xo, -xi, AX_F, R, R)]
    # ★ハブは面一（正面図でロールの外に出っ張りは無い。5mm だけ出して色を見せる）
    hub = [cyl_x(xo, xo + 5, AX_F, R, 250, 32), cyl_x(-xo - 5, -xo, AX_F, R, 250, 32)]
    # ★車軸。無いとロールが前フレーム（±430）から 70mm 離れて浮く（2026-12-11 指摘）
    axle = [cyl_x(-xo, xo, AX_F, R, 120, 24)]
    return {STEEL: merge(steel), DARK: merge(hub + axle)}


def make_rear_roll():
    """後ロール 1 本（φ1,620 × 1,100）"""
    w = REAR_ROLL_W / 2
    # ★車軸。後ロール（±550）と側板（±580〜）の間をつなぐ
    return {STEEL: merge([cyl_x(-w, w, AX_R, R, R)]), DARK: merge([cyl_x(-775, 775, AX_R, R, 120, 24)])}
    #   ★車軸の端は側板の外面（±760）から 15mm 出す。同じ面だと奥行きの取り合いでちらつく


def make_front_frame():
    """前フレーム。前ロールの間（正面図 ±430）の柱と、ロールの上のフェンダ"""
    y = []
    # 中央の柱: 正面図 x ±430・z 330〜、側面図で天端が s 250 の 1,530 → s 1,430 の 1,830 へ上がる
    y.append(slope(-430, 430, 150, 1430, CLEARANCE, 1530, 1830))
    y.append(bx(-430, 430, 1430, 1745, 420, 1830))
    # フェンダ（正面図 x ±500〜±1,050・天端 1,630）
    #   ★内側は中央の柱（±430）まで延ばして柱につなぐ。ロールの天端に触れているだけだと浮いて見える
    y += both(bx, 430, FRONT_GAP / 2 + FRONT_ROLL_W, 150, 1500, 1620, 1660)
    lamps = [bx(-370, -230, 140, 150, 600, 700), bx(230, 370, 140, 150, 600, 700)]
    return {YELLOW: merge(y), GLASS: merge(lamps)}


def make_rear_frame():
    """後フレーム。後ロールを左右から挟む側板・エンジンフード・後ろの横梁"""
    y = []
    # 側板（後面図 x ±580〜±760、側面図 s 2,670〜4,780・z 500〜1,050）
    y += both(bx, 580, 760, 2670, 4780, 500, 1050)
    # 後ロールの軸受けの腕（側面図で斜めの板: 下 s 4,540〜4,790 の z 1,050 → 上 s 4,780〜4,930 の z 1,500）
    for x0, x1 in ((580, 760), (-760, -580)):
        q = [(4540, 1050), (4790, 1050), (4930, 1500), (4780, 1500)]
        y.append(hexa([[x0, S0 - q[0][0], q[0][1]], [x0, S0 - q[1][0], q[1][1]],
                       [x1, S0 - q[1][0], q[1][1]], [x1, S0 - q[0][0], q[0][1]],
                       [x0, S0 - q[3][0], q[3][1]], [x0, S0 - q[2][0], q[2][1]],
                       [x1, S0 - q[2][0], q[2][1]], [x1, S0 - q[3][0], q[3][1]]]))
    # 後ろの横梁（後面図 z 1,240〜1,500・x ±760）
    y.append(bx(-760, 760, 4850, 4950, 1240, 1500))
    # エンジンフード（側面図 s 2,700〜3,540 天端 1,555 → s 4,110 で 1,050 へ下がる）
    y.append(bx(-700, 700, 2700, 3540, 1050, 1555))
    y.append(slope(-700, 700, 3540, 4110, 1050, 1555, 1060))
    # 下回り（地上高 340）
    under = [bx(-580, 580, 2690, 3320, CLEARANCE, 500)]     # ★側板（±580）まで。離すと浮く
    return {YELLOW: merge(y), DARK: merge(under)}


def make_platform():
    """中央（屈折部）・運転席の床・座席・ハンドル・手すり・キャノピ・ミラー"""
    yel, dark, blk = [], [], []
    # 屈折部（側面図 s 1,745〜2,230・z 440〜1,310）と下の箱
    yel.append(bx(-400, 400, 1745, 2230, 440, 1310))
    dark.append(bx(-400, 400, 1510, 2320, CLEARANCE, 500))
    # 屈折部の後ろのポンプ・油圧まわり（側面図 s 2,230〜2,670・z 500〜1,180 の白い部分）
    dark.append(bx(-350, 350, 2230, 2670, 500, 1180))
    # 床（後面図 x ±760・z 1,300〜1,450 / 側面図 s 1,430〜2,700）
    dark.append(bx(-760, 760, 1430, 2700, 1310, 1450))
    yel.append(bx(-760, 760, 1430, 2700, 1180, 1310))
    # 座席 2 つ（後面図 x ±390〜±790、側面図 s 2,150〜2,450）。前向き
    for sg in (1, -1):
        x0, x1 = sorted((sg * 390, sg * 790))
        blk.append(bx(x0, x1, 2150, 2400, 1450, 1900))           # 台と座面
        blk.append(bx(x0, x1, 2380, 2450, 1900, 2250))           # 背もたれ
        # 手すり（側面図 s 2,160〜2,660・z 1,830〜2,000）
        # ★管の枠で組む（柱 3 本＋上の横棒 2 本）。柱は床（天端 1,450）に立てる。
        #   板 1 枚＋横棒だと、横棒の端が座席の横で宙に出て見えた（2026-12-11）
        xo0, xo1 = sorted((sg * 730, sg * 770))                  # 外側の列
        xi0, xi1 = sorted((sg * 400, sg * 440))                  # 内側の柱
        for sp in (2160, 2620):
            yel.append(bx(xo0, xo1, sp, sp + 40, 1450, 2000))
        yel.append(bx(xi0, xi1, 2620, 2660, 1450, 2000))
        yel.append(bx(xo0, xo1, 2160, 2660, 1960, 2000))         # 外側の上の横棒
        yel.append(bx(min(xi0, xo0), max(xi1, xo1), 2620, 2660, 1960, 2000))   # 後ろの上の横棒
    # 操作台（正面図 x −410〜+180・z 1,880〜2,080）とハンドル 2 つ（x ±610・z 約 2,100）
    yel.append(bx(-410, 180, 1500, 1700, 1450, 2080))
    for sg in (1, -1):
        x0, x1 = sorted((sg * 560, sg * 660))
        yel.append(bx(x0, x1, 1560, 1700, 1450, 2060))           # 柱（★ハンドルの下面 2,050 まで届かせる）
        blk.append(cyl_z(sg * 610, S0 - 1680, 2050, 2090, 185))  # ハンドル
    # キャノピ（正面図 柱は x −200〜−100 の 1 本 = 側面図で 2 本の管、屋根 x ±930・z 2,940〜3,060）
    for s in (2420, 2560):
        yel.append(bx(-200, -100, s - 30, s + 30, 1450, 2940))
    yel.append(bx(-930, 930, 1495, 2850, 2940, HEIGHT))
    # ミラー（正面図 x ±1,030〜±1,170・z 2,150〜2,380）。側面図では s≒1,400 に立つ棒が見える。
    #   ★前フェンダ（x ±500〜±1,050・s 150〜1,500・天端 1,660）の上に柱を立てて支える
    for sg in (1, -1):
        x0, x1 = sorted((sg * 1030, sg * 1170))
        blk.append(bx(x0, x1, 1390, 1420, 2150, 2380))
        p0, p1 = sorted((sg * 880, sg * 920))
        blk.append(bx(p0, p1, 1385, 1425, 1640, 2270))           # 柱
        a0, a1 = sorted((sg * 880, sg * 1030))
        blk.append(bx(a0, a1, 1395, 1415, 2240, 2270))           # 腕
    return {YELLOW: merge(yel), DARK: merge(dark), BLACK: merge(blk)}


PARTS = {"front_rolls": make_front_rolls, "rear_roll": make_rear_roll,
         "front_frame": make_front_frame, "rear_frame": make_rear_frame,
         "platform": make_platform}


def build():
    return {k: f() for k, f in PARTS.items()}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/SAKAI_R2-4"
    os.makedirs(out, exist_ok=True)
    parts = build()
    index, allv = {}, []
    for name, groups in parts.items():
        write_glb(os.path.join(out, name + ".glb"), groups, name=name)
        v = np.concatenate([g[0] for g in groups.values()])
        nt = sum(len(g[1]) for g in groups.values())
        allv.append(v)
        lo, hi = v.min(axis=0), v.max(axis=0)
        index[name] = {"file": name + ".glb", "tris": int(nt),
                       "min": [round(float(x), 1) for x in lo],
                       "max": [round(float(x), 1) for x in hi]}
        print("  %-12s 三角形 %5d  x %6.0f..%6.0f  y %6.0f..%6.0f  z %5.0f..%5.0f"
              % (name, nt, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    io.open(os.path.join(out, "_parts.json"), "w", encoding="utf-8",
            newline="\n").write(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    a = np.concatenate(allv)
    lo, hi = a.min(axis=0), a.max(axis=0)
    print("\n全体  全長(y) %.0f / 全幅(x・ミラー込み) %.0f / 全高 %.0f"
          % (hi[1] - lo[1], hi[0] - lo[0], hi[2] - lo[2]))
    print("諸元  全長 %.0f / 全幅 %.0f（ミラー除く）/ 全高 %.0f" % (LENGTH, WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
