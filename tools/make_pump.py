# -*- coding: utf-8 -*-
"""コンクリートポンプ車（ブーム 3 段）を、動く部品に分けて組む。

  元: icon_kenki 部品集の ◆ポンプ車.dwg（DAM/kenki/work/pump/pump1.dwg に写した）。
      CAD の STLOUT で割った立体（DAM/kenki/work/pump/mesh1/、make_mesh.lsp の出力）を使う。
  ★図面の単位は m、前が −X、右が +Y。ここで mm・+y 前・+x 右・z 上に直す。
  ★図面はポンプを打つ形（ジャッキを下ろし、タイヤが 130mm 浮いている）。
  ★動く部品は、部品の原点をその軸（pivot）に置いて書く。_parts.json の parent・pivot・axis を見て組む。
      回す角度は図面の形を 0 度とする。ブームの軸は +x（右向き）で、正の角度で先が上がる。

  座標: 原点 = 前輪と後ろの 2 軸の真ん中の真ん中・左右の真ん中・地面。

  使い方:
    python tools/make_pump.py models/pump
"""
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_parts as mp                                         # noqa: E402
from make_bt400 import write_glb                               # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "..", "..", "DAM", "kenki", "work", "pump", "mesh1")

# ---------------------------------------------------------------- 図面から読んだ数字（m）
FRONT_AXLE_X = -1.27                       # 前輪（s18・s28）の芯
REAR_AXLE_X = (3.23 + 4.52) / 2            # 後ろの 2 軸の真ん中
X0 = (FRONT_AXLE_X + REAR_AXLE_X) / 2
Y_MID = 13.9567                            # 旋回の軸（ブームのブロックの挿入点）＝車の左右の真ん中
SLEW = (0.107, 13.9567, 1.928)             # 旋回の軸（ブームのブロックの挿入点）
J0 = (0.81, 3.22)                          # 1 段目の根元のピン（x, z）。pv/joints.png で読んだ
J1 = (-2.53, 11.22)                        # 1 段目と 2 段目
J2 = (-7.53, 16.72)                        # 2 段目と 3 段目
HOSE = (-10.16, 10.97)                     # 先端ホースの付け根（ここで垂れ下がる）
CYL_BOT = (0.205, 2.72)                    # 1 段目を起こすシリンダの下のピン
CYL_TOP = (0.165, 5.065)                   # 同じく上（1 段目の腹に付く）
JACK_STROKE = 0.40                         # ジャッキを上げる量（m）
WHEEL_LIFT = 0.087                          # 前のタイヤの下端（後ろのタイヤは 0.13。図面のまま）

N = lambda a: ["s%d" % i for i in a]       # noqa: E731
PARTS = {
    # 名前: (部品, 親, 軸の点（図面 m）, 回す向き（機械の座標）)
    "body":   (None, None, None, None),                  # 残り全部
    "jacks":  (N([59, 63, 65, 67]), "body", None, [0, 0, 1]),  # 上下に動く
    "turret": (N([99, 83, 84, 85, 87, 88, 89, 90, 91, 92, 93, 94]), "body", (SLEW[0], SLEW[1], SLEW[2]), [0, 0, 1]),
    "cyl1":   (N([105, 106, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124,
                  125, 126, 107, 108, 109, 110, 95, 96]), "turret", (CYL_BOT[0], Y_MID, CYL_BOT[1]), [1, 0, 0]),
    "boom1":  (N([86, 98]), "turret", (J0[0], Y_MID, J0[1]), [1, 0, 0]),
    "boom2":  (N([103, 104]), "boom1", (J1[0], Y_MID, J1[1]), [1, 0, 0]),
    "boom3":  (N([97, 100]), "boom2", (J2[0], Y_MID, J2[1]), [1, 0, 0]),
    "hose":   (N([101, 102]), "boom3", (HOSE[0], Y_MID, HOSE[1]), [1, 0, 0]),
}
ORDER = ["body", "jacks", "turret", "cyl1", "boom1", "boom2", "boom3", "hose"]


def to_machine(p):
    """図面（m・前 −X・右 +Y）→ 機械（mm・+y 前・+x 右）"""
    p = np.atleast_2d(p)
    return np.c_[(p[:, 1] - Y_MID) * 1000.0, -(p[:, 0] - X0) * 1000.0, p[:, 2] * 1000.0]


def pieces():
    got = {nm: (v, t, aci) for nm, v, t, aci, top, kind in mp.read(MESH)}
    used = set()
    out = {}
    for part in ORDER[1:]:
        out[part] = [got[n] for n in PARTS[part][0] if n in got]
        used |= set(PARTS[part][0])
    out["body"] = [got[n] for n in got if n not in used and n.startswith("s") and int(n[1:]) < 83]
    rest = [n for n in got if n not in used and int(n[1:]) >= 83]
    if rest:
        print("どの部品にも入っていない:", rest)
    return out


def pivot_of(part):
    p = PARTS[part][2]
    if p is None:
        return np.zeros(3)
    return to_machine(np.array(p))[0]


def build_local():
    """{部品: {色: (頂点（部品の原点＝pivot）, 三角形)}}"""
    out = {}
    for part, lst in pieces().items():
        g = {}
        for v, t, aci in lst:
            vm = to_machine(v) - pivot_of(part)
            c = mp.rgba(aci)
            if c in g:
                V, T = g[c]
                g[c] = (np.r_[V, vm], np.r_[T, t + len(V)])
            else:
                g[c] = (vm, t)
        out[part] = {c: mp.weld(V, T, 2) for c, (V, T) in g.items()}
    return out


def rot(axis, deg):
    a = np.array(axis, float)
    a /= np.linalg.norm(a)
    th = math.radians(deg)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def pose(pose=None):
    """角度（度）を与えて世界の座標へ組む。pose = {部品: 角度}（jacks は m の上げ量 0〜1）。
       hose は pose に無ければ真下へ垂れるよう、親の角度の和を打ち消す"""
    pose = dict(pose or {})
    loc = build_local()
    M = {}           # 部品 → (R, T)：local → world
    for part in ORDER:
        _, par, _, ax = PARTS[part]
        pv = pivot_of(part)
        if par is None:
            R, T = np.eye(3), np.zeros(3)
            lift = -WHEEL_LIFT * 1000 * pose.get("jacks", 0.0)
            T = np.array([0, 0, lift])
        else:
            Rp, Tp = M[par]
            ppv = pivot_of(par)
            if part == "jacks":
                R = Rp
                T = Rp @ (pv - ppv) + Tp + np.array([0, 0, JACK_STROKE * 1000 * pose.get("jacks", 0.0)])
            else:
                ang = pose.get(part, 0.0)
                if part == "hose" and "hose" not in pose:
                    ang = -sum(pose.get(k, 0.0) for k in ("boom1", "boom2", "boom3"))
                if part == "cyl1" and "cyl1" not in pose:
                    ang = cyl_angle(pose.get("boom1", 0.0))
                R = Rp @ rot(ax, ang)
                T = Rp @ (pv - ppv) + Tp
        M[part] = (R, T)
    out = {}
    for part, g in loc.items():
        R, T = M[part]
        out[part] = {c: (v @ R.T + T, t) for c, (v, t) in g.items()}
    return out


def cyl_angle(b1):
    """1 段目を b1 度起こしたとき、シリンダの向きを上のピンへ向ける角度（伸び縮みは見ない）"""
    bot = to_machine(np.array([CYL_BOT[0], Y_MID, CYL_BOT[1]]))[0]
    top = to_machine(np.array([CYL_TOP[0], Y_MID, CYL_TOP[1]]))[0]
    j0 = to_machine(np.array([J0[0], Y_MID, J0[1]]))[0]
    top2 = rot([1, 0, 0], b1) @ (top - j0) + j0
    a0 = math.atan2(top[2] - bot[2], top[1] - bot[1])
    a1 = math.atan2(top2[2] - bot[2], top2[1] - bot[1])
    return math.degrees(a1 - a0)


def build():
    return pose()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "models/pump"
    os.makedirs(out, exist_ok=True)
    loc = build_local()
    index = {}
    for part in ORDER:
        g = loc[part]
        write_glb(os.path.join(out, part + ".glb"), g, name=part)
        v = np.concatenate([x[0] for x in g.values()])
        nt = sum(len(x[1]) for x in g.values())
        _, par, _, ax = PARTS[part]
        e = {"file": part + ".glb", "tris": int(nt),
             "min": [round(float(x), 1) for x in v.min(axis=0)],
             "max": [round(float(x), 1) for x in v.max(axis=0)]}
        if par:
            e["parent"] = par
            e["pivot"] = [round(float(x), 1) for x in pivot_of(part)]
            e["axis"] = ax
        index[part] = e
    index["body"]["note"] = ("部品の原点 = pivot（親と同じ座標で書いた位置）。子は親の pivot からの差で置き、axis まわりに回す。"
                             "図面の形が 0 度。boom1〜3・hose・cyl1 は +x まわり（正で先が上がる）、turret は z まわり。")
    index["jacks"]["note"] = ("z へ上げ下げする（axis は動く向き）。図面はジャッキを下ろした形でタイヤが %d mm 浮いている。"
                              "走る形にするときは jacks を %d mm 上げ、body から下を全部 %d mm 下げる"
                              % (WHEEL_LIFT * 1000, JACK_STROKE * 1000, WHEEL_LIFT * 1000))
    index["hose"]["note"] = "真下へ垂らすには、boom1〜3 の角度の和を打ち消す角度で回す"
    index["cyl1"]["note"] = ("1 段目を起こすシリンダ。上のピン %s（mm・機械の座標）へ向ける。伸び縮みは入れていない"
                             % [round(float(x), 1) for x in to_machine(np.array([CYL_TOP[0], Y_MID, CYL_TOP[1]]))[0]])
    json.dump(index, open(os.path.join(out, "_parts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(out, sum(e["tris"] for e in index.values()))


if __name__ == "__main__":
    main()
