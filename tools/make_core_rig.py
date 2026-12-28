"""core_bh1〜4（make_core.py が作った body.glb・att*.glb）を、関節で動く部品に分ける。

  python make_core_rig.py core_bh1      → _core_src/core_bh1/ を読み、models/core_bh1/ を部品ごとの GLB と _parts.json で書き直す
  （models/core_bh1/ の古い GLB は消してから書く。_core_src/ は make_core.py が作る・git に入れない）

- 部品の形式は backhoe011 と同じ（parent・pivot・axis・aim・label・limit・linkage）。
  base / turret / boom / boom_cyl0,1 / arm / arm_cyl0,1 / bucket_cyl0,1 / lever は車体から、
  bucket と link はアタッチメントごとに（bucket_att1.glb・link_att1.glb …）。_parts.json の attachments に
  アタッチメントごとの link の pivot（バケット側のピン）と link の長さを書く。表示ではこの 2 つを差し替える
- 車体の部品は、三角形のつながり（連結成分）の番号で SPEC に書く（番号は core_comps.comps が body.glb から決める）。
  ピンの中心（y, z）は 2 つの部品の接する所の丸から測ったもの（kenki/work/core/joints.py）
- SPEC に無い小さい塊は、いちばん近い部品に付ける。最高点が z < BASE_Z の塊は下部走行体（base）
- アタッチメントの塊: lever の先のピン（LT）から 120mm 以内の塊のうち、lever のピンにも近いものが lever、
  バケットシリンダの向きへ 300mm 以上のびるものが bucket_cyl1、残りが link（core_bh4 は lever と筒と棒がアタッチメントの側にある）。
  バケットシリンダの根元のピンの近くから先のピンの向きへのびる塊は bucket_cyl0。BK より 1200mm 以上上へのびる塊はアームの一部
  （core_bh3 はアームの形がアタッチメントで違う）として extra_arm に入れる。
  アームの先から遠い塊（運転席の上のアンテナなど）はいちばん近い車体の部品、残りが bucket
- 範囲（limit）: シリンダの長さが「筒+100（縮みきり）」〜「筒+棒-200（伸びきり）」に入る角度。リンクが解けない角度も外す
"""
import os, sys, json
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_bt400 import write_glb                             # noqa: E402
from core_comps import comps, ring                           # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE_Z = 100.0          # 下部走行体: 最高点が「上部旋回体のいちばん低い所 + BASE_Z」より低い塊
CAP = {"arm": (-60, 120), "bucket": (-140, 60)}   # シリンダの長さで決まらないときの上限・下限（度）
ARM_PIN_Z = 700.0       # ブームの下限: アームの付け根のピンがこの高さより下がらない（シリンダが縮みきらない形があるため）
X, Z = [1, 0, 0], [0, 0, 1]
SPEC = {
    "core_bh1": dict(
        comp=dict(boom=[8], boom_cyl0=[7], boom_cyl1=[3], arm=[10], arm_cyl0=[9], arm_cyl1=[4],
                  bucket_cyl0=[11], bucket_cyl1=[5], lever=[12]),
        pin=dict(boom=(-130.0, 1420.6), boom_cyl0=(250.0, 1120.5), boom_cyl1=(833.2, 3462.3), arm_cyl0=(1434.5, 4104.3),
                 arm=(3783.2, 4410.0), arm_cyl1=(3969.2, 5081.1), bucket_cyl0=(4369.5, 4017.4), lever=(4078.7, 2121.8),
                 tip=(4637.7, 2305.7), bucket=(4091.6, 1771.9))),
    "core_bh2": dict(
        comp=dict(boom=[4], boom_cyl0=[2, 3], boom_cyl1=[0, 6], arm=[7], arm_cyl0=[5], arm_cyl1=[8],
                  bucket_cyl0=[10], bucket_cyl1=[9], lever=[12, 13]),
        pin=dict(boom=(-1785.4, 1692.7), boom_cyl0=(-837.8, 1461.3), boom_cyl1=(-253.5, 3537.8), arm_cyl0=(440.7, 4086.9),
                 arm=(3018.9, 3928.8), arm_cyl1=(3177.0, 4686.0), bucket_cyl0=(3643.0, 3688.6), lever=(3326.7, 1668.4),
                 tip=(3838.3, 1948.0), bucket=(3346.2, 1339.2))),
    "core_bh3": dict(
        comp=dict(boom=[3], boom_cyl0=[1, 2], boom_cyl1=[4, 5], arm=[7], arm_cyl0=[6], arm_cyl1=[8],
                  bucket_cyl0=[10], bucket_cyl1=[13], lever=[11, 12]),
        pin=dict(boom=(-2040.2, 2042.8), boom_cyl0=(-1472.6, 1246.3), boom_cyl1=(-130.9, 3775.0), arm_cyl0=(545.3, 4332.7),
                 arm=(3352.6, 4189.6), arm_cyl1=(3488.0, 5028.7), bucket_cyl0=(3958.9, 3938.0), lever=(3701.3, 1697.3),
                 tip=(4341.1, 1688.0), bucket=(3720.9, 1287.8))),
    # 緑: バケットシリンダの棒と手前のリンク（lever）はアタッチメントの側にある（アタッチメントごとに取る）
    "core_bh4": dict(
        comp=dict(boom=[30], boom_cyl0=[28, 29], boom_cyl1=[2, 3], arm=[32], arm_cyl0=[31], arm_cyl1=[4],
                  bucket_cyl0=[], bucket_cyl1=[], lever=[]),
        pin=dict(boom=(270.0, 1761.1), boom_cyl0=(819.9, 1330.8), boom_cyl1=(2205.0, 4142.7), arm_cyl0=(2695.0, 4773.4),
                 arm=(5521.6, 5128.1), arm_cyl1=(5856.7, 5948.6), bucket_cyl0=(6191.7, 4712.7), lever=(5561.5, 2629.6),
                 tip=(5988.2, 2179.5), bucket=(5521.7, 2211.2))),
}
# アタッチメントごとの指定（番号は att の番号）: tip = lever の先のピンが車体の値と違うもの、
#   split = link がバケットと 1 つの塊につながっているもの。lever の先 → この点 の線分から 90mm 以内の三角形を link に分ける
ATT = {"core_bh3": {3: dict(split=(4047.9, 960.8))},
       "core_bh4": {3: dict(tip=(6033.0, 2689.1)), 4: dict(tip=(6033.0, 2689.1))}}
# 部品の木: 名前: (親, 回転軸, ピン（SPEC の pin の名前）)
TREE = {"base": (None, None, None), "turret": ("base", Z, None),
        "boom": ("turret", X, "boom"), "boom_cyl0": ("turret", X, "boom_cyl0"), "boom_cyl1": ("boom", X, "boom_cyl1"),
        "arm": ("boom", X, "arm"), "arm_cyl0": ("boom", X, "arm_cyl0"), "arm_cyl1": ("arm", X, "arm_cyl1"),
        "bucket": ("arm", X, "bucket"), "lever": ("arm", X, "lever"), "link": ("bucket", X, None),
        "bucket_cyl0": ("arm", X, "bucket_cyl0"), "bucket_cyl1": ("lever", X, "tip")}
CYL = {"boom": ("boom_cyl0", "boom_cyl1"), "arm": ("arm_cyl0", "arm_cyl1"), "bucket": ("bucket_cyl0", "bucket_cyl1")}
LABEL = {"turret": "旋回", "boom": "ブーム", "arm": "アーム", "bucket": "バケット"}


def glb_tris(path):
    # GLB を三角形と色へ（ict_ar-viewer の glb.py が書いた形: 位置と添字、色はマテリアル）
    import struct
    b = open(path, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n]); bn = b[20 + n + 8:]
    T, C = [], []
    for mesh in j["meshes"]:
        for pr in mesh["primitives"]:
            a = j["accessors"][pr["attributes"]["POSITION"]]; v = j["bufferViews"][a["bufferView"]]
            P = np.frombuffer(bn, np.float32, a["count"] * 3, v["byteOffset"] + a.get("byteOffset", 0)).reshape(-1, 3)
            if "indices" in pr:
                ia = j["accessors"][pr["indices"]]; iv = j["bufferViews"][ia["bufferView"]]
                I = np.frombuffer(bn, {5125: np.uint32, 5123: np.uint16}[ia["componentType"]], ia["count"], iv["byteOffset"] + ia.get("byteOffset", 0))
                P = P[I.reshape(-1, 3)]
            else:
                P = P.reshape(-1, 3, 3)
            col = tuple(j["materials"][pr["material"]]["pbrMetallicRoughness"]["baseColorFactor"])
            T.append(P.astype(np.float64)); C += [col] * len(P)
    return np.concatenate(T), C


def assign(T, lab, groups, base_z):
    """塊ごとに部品名を決める。groups = {部品名: [塊の番号]}。残りは base か、いちばん近い部品"""
    name = {}
    for nm, ks in groups.items():
        for k in ks: name[k] = nm
    trees = {nm: cKDTree(np.concatenate([T[lab == k].reshape(-1, 3) for k in ks])) for nm, ks in groups.items() if ks}
    for k in np.unique(lab):
        if k in name: continue
        v = T[lab == k].reshape(-1, 3)
        if v[:, 2].max() < base_z: name[k] = "base"; continue
        name[k] = min(trees, key=lambda nm: trees[nm].query(v)[0].min())
    return name


def rot_x(v, a):
    c, s = np.cos(a), np.sin(a); y, z = v[..., 0], v[..., 1]
    return np.stack([c * y - s * z, s * y + c * z], -1)


def circ(c0, r0, c1, r1, s):
    d = np.linalg.norm(c1 - c0); t = (r0 * r0 - r1 * r1 + d * d) / (2 * d); h2 = r0 * r0 - t * t
    if h2 < 0 or d < 1e-9: return None
    u = (c1 - c0) / d; n = np.array([-u[1], u[0]])
    return c0 + u * t + s * np.sqrt(h2) * n


def main(mid, outdir=None):
    sp = SPEC[mid]; d = os.path.join(ROOT, "_core_src", mid); out = outdir or os.path.join(ROOT, "models", mid)
    info = json.load(open(os.path.join(d, "_parts.json"), encoding="utf-8"))
    atts = info["attachments"]
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):                                        # 前の版の GLB を残さない
        if f.endswith(".glb") or f == "_parts.json": os.remove(os.path.join(out, f))
    T, C = glb_tris(os.path.join(d, "body.glb")); lab = comps([(t, None) for t in T])
    groups = {nm: ks for nm, ks in sp["comp"].items() if ks}
    # turret は SPEC の部品・base 以外のいちばん大きい塊から
    u, cnt = np.unique(lab, return_counts=True)
    used = {k for ks in groups.values() for k in ks}
    big = [k for k in u[np.argsort(-cnt)] if k not in used and T[lab == k].reshape(-1, 3)[:, 2].max() >= 1500][0]
    groups["turret"] = [big]
    base_z = T[lab == big].reshape(-1, 3)[:, 2].min() + BASE_Z
    name = assign(T, lab, groups, base_z)
    xm = float(T[np.isin(lab, sp["comp"]["boom"])].reshape(-1, 3)[:, 0].mean())
    pin = {k: np.array([xm, *v]) for k, v in sp["pin"].items()}
    piv = {"base": np.zeros(3), "turret": np.zeros(3)}
    for nm, (par, ax, pk) in TREE.items():
        if pk: piv[nm] = pin[pk]
    parts = {nm: ([], []) for nm in TREE}
    for k in np.unique(lab):
        m = lab == k; parts[name[k]][0].append(T[m]); parts[name[k]][1].extend([C[i] for i in np.where(m)[0]])
    # アタッチメント
    BK = pin["bucket"][1:]; att_out = []
    for ai, a in enumerate(atts, 1):
        ov = ATT.get(mid, {}).get(ai, {})
        LT = np.array(ov.get("tip", pin["tip"][1:]))
        Ta, Ca = glb_tris(os.path.join(d, a["file"] + ".glb")); la = comps([(t, None) for t in Ta])
        if "split" in ov:                                     # link をバケットから切り分ける
            q = np.array(ov["split"]); u = (q - LT) / np.linalg.norm(q - LT); c = Ta.mean(1)[:, 1:] - LT
            tt = np.clip(c @ u, 0, np.linalg.norm(q - LT)); dd = np.linalg.norm(c - tt[:, None] * u, axis=1)
            near = np.linalg.norm(c, axis=1) < 150
            k0 = np.bincount(la[near]).argmax(); la = la.copy(); la[(la == k0) & (dd < 90)] = la.max() + 1
        L0, K0 = pin["lever"][1:], pin["bucket_cyl0"][1:]
        role = {}
        for k in np.unique(la):
            vv = Ta[la == k].reshape(-1, 3)[:, 1:]
            if np.linalg.norm(vv - K0, axis=1).min() < 120 and ((vv - K0) @ ((LT - K0) / np.linalg.norm(LT - K0))).max() > 300:
                role[k] = "bucket_cyl0"; continue                # バケットシリンダの筒（core_bh4）
            if np.linalg.norm(vv - LT, axis=1).min() > 120 and np.linalg.norm(vv - L0, axis=1).min() < 120 and len(vv) // 3 <= 60:
                role[k] = "lever"; continue                      # lever の付け根のピン（core_bh4 その 2）
            if np.linalg.norm(vv - LT, axis=1).min() > 120:
                if (vv[:, 1] - BK[1]).max() > 1200: role[k] = "arm_extra"  # BK より上へ大きくのびる＝アームの一部（core_bh3）
                continue
            if np.linalg.norm(vv - L0, axis=1).min() < 120: role[k] = "lever"
            elif ((vv - LT) @ ((K0 - LT) / np.linalg.norm(K0 - LT))).max() > 300: role[k] = "bucket_cyl1"
            else: role[k] = "link"
        if "link" not in role.values():                       # 120 以内に無ければ、いちばん近い塊
            dist = {k: np.linalg.norm(Ta[la == k].reshape(-1, 3)[:, 1:] - LT, axis=1).min() for k in np.unique(la) if k not in role}
            role[min(dist, key=dist.get)] = "link"
        v = np.unique(np.round(np.concatenate([Ta[la == k] for k, r in role.items() if r == "link"]).reshape(-1, 3)[:, 1:], 1), axis=0)
        _, c1, _ = ring(v[np.linalg.norm(v - LT, axis=1) > 150])
        L1 = np.array([xm, *c1])
        sub = {"bucket": ([], []), "link": ([], []), "lever": ([], []), "bucket_cyl0": ([], []), "bucket_cyl1": ([], [])}; extra = {}
        bt = {nm: cKDTree(np.concatenate(parts[nm][0]).reshape(-1, 3)) for nm in ("turret", "boom", "arm")}
        for k in np.unique(la):
            m = la == k; vv = Ta[m].reshape(-1, 3); cc = [Ca[i] for i in np.where(m)[0]]
            if k in role: tgt = "arm" if role[k] == "arm_extra" else role[k]
            elif np.linalg.norm(vv[:, 1:] - BK, axis=1).min() > 1500:
                tgt = min(bt, key=lambda nm: bt[nm].query(vv)[0].min())     # 車体の上の違い（アンテナなど）
            else: tgt = "bucket"
            if tgt in sub: sub[tgt][0].append(Ta[m]); sub[tgt][1].extend(cc)
            else: extra.setdefault(tgt, ([], []))[0].append(Ta[m]); extra[tgt][1].extend(cc)
        att_out.append(dict(a=a, sub=sub, extra=extra, L1=L1, tip=np.array([xm, *LT])))
    # 書き出し
    os.makedirs(out, exist_ok=True)
    def write(nm, tl, cl, p):
        if not tl: return None
        Tt = np.concatenate(tl) - p; g = {}
        for col in dict.fromkeys(cl):
            m = np.array([c == col for c in cl]); t = Tt[m].reshape(-1, 3)
            g[col] = (t.astype(np.float32), np.arange(len(t)).reshape(-1, 3))
        write_glb(os.path.join(out, nm + ".glb"), g, name=nm)
        vv = Tt.reshape(-1, 3)
        return {"file": nm + ".glb", "tris": int(len(Tt)), "min": vv.min(0).round(1).tolist(), "max": vv.max(0).round(1).tolist()}
    index = {}
    for nm, (par, ax, pk) in TREE.items():
        if nm in ("bucket", "link") or not parts[nm][0]: continue
        e = write(nm, *parts[nm], piv[nm])
        if par: e.update(parent=par, pivot=piv[nm].round(1).tolist(), axis=ax)
        index[nm] = e
    alist = []
    for i, x in enumerate(att_out, 1):
        e = {"src": x["a"]["src"], "bucket": write("bucket_att%d" % i, *x["sub"]["bucket"], piv["bucket"]),
             "link": write("link_att%d" % i, *x["sub"]["link"], x["L1"]),
             "link_pivot": x["L1"].round(1).tolist(), "link_len": round(float(np.linalg.norm(x["L1"][1:] - x["tip"][1:])), 2),
             "tip": x["tip"].round(2).tolist(), "lever_len": round(float(np.linalg.norm(x["tip"][1:] - pin["lever"][1:])), 2)}
        e["_rod"] = x["sub"]["bucket_cyl1"][0]; e["_tube"] = x["sub"]["bucket_cyl0"][0]
        for nm in ("lever", "bucket_cyl0", "bucket_cyl1"):   # 車体に無い部品（core_bh4）はアタッチメントごとに持つ
            if x["sub"][nm][0]: e[nm] = write("%s_att%d" % (nm, i), *x["sub"][nm], x["tip"] if nm == "bucket_cyl1" else piv[nm])
        for nm, (tl, cl) in x["extra"].items(): e["extra_" + nm] = write("%s_att%d" % (nm, i), tl, cl, piv[nm]); e["extra_" + nm]["parent"] = nm
        alist.append(e)
    a0 = alist[0]
    for nm in ("lever", "bucket_cyl0", "bucket_cyl1"):
        if nm not in index:
            par, ax, pk = TREE[nm]; index[nm] = dict(a0[nm], parent=par, pivot=piv[nm].round(1).tolist(), axis=ax)
    for b, r in CYL.values(): index[b]["aim"], index[r]["aim"] = r, b
    index["bucket"] = dict(a0["bucket"], parent="arm", pivot=piv["bucket"].round(1).tolist(), axis=X)
    index["link"] = dict(a0["link"], parent="bucket", pivot=a0["link_pivot"], axis=X)
    index["lever"]["linkage"] = {"tip": a0["tip"], "lever": a0["lever_len"], "link": a0["link_len"]}
    lim = limits(index, parts, piv, alist)
    for nm, l in lim.items(): index[nm].update(label=LABEL[nm], limit=list(l))
    index["turret"].update(label=LABEL["turret"], limit=[-180, 180])
    index["base"]["note"] = (
        "子は親の pivot からの差で置き、axis まわりに回す（x まわりは正で先が上がる、z まわりは正で左へ回る）。図面の形が全部 0 度。"
        "人が動かすのは label のある 4 つ（limit は度）。aim のある部品は、aim の部品の pivot へ向くように回す。"
        "lever と link は、先のピン（linkage.tip）が両方で重なる角度に回す（backhoe011 と同じ）。"
        "attachments の 1 つを選ぶと、bucket と link の GLB、link の pivot、linkage の tip・lever・link（長さ）を差し替える"
        "（lever・bucket_cyl0・bucket_cyl1 を持つアタッチメントは、それも差し替える）。"
        "extra_* はそのアタッチメントのときだけ、その親の部品に足すもの（アンテナなど）")
    for e in alist: e.pop("_rod", None); e.pop("_tube", None)
    index["attachments"] = alist
    index["source"] = {"attachments": atts, "note": "_core_src/ の att*.glb（make_core.py が作る）から分けた"}
    json.dump(index, open(os.path.join(out, "_parts.json"), "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    for i, e in enumerate(alist, 1):
        top = e["bucket"]["max"][2]
        if top > 700: print("  ★att%d の bucket が BK より %.0f mm 上まである（アームの一部が混じっていないか見る）" % (i, top))
    print(mid, {nm: index[nm]["tris"] for nm in TREE if nm in index}, "limits", lim,
          "links", [(a["link_len"], a["link_pivot"][1:]) for a in alist])
    return index


def kin(index, ang, att=None):
    """y-z の平面で各ピンの位置を出す（ang = {boom, arm, bucket} 度）。リンクが解けなければ None"""
    P = {k: np.array(v["pivot"][1:]) for k, v in index.items() if isinstance(v, dict) and "pivot" in v and v.get("axis") == X}
    a = att or index["attachments"][0]
    R = lambda v, t: rot_x(np.asarray(v), np.radians(t))
    b, ar, bk = ang.get("boom", 0), ang.get("arm", 0), ang.get("bucket", 0)
    B0 = P["boom"]
    w = lambda p, base, t: base + R(p - base, t)
    # boom の子
    arm0 = w(P["arm"], B0, b); c1 = w(P["boom_cyl1"], B0, b); a0 = w(P["arm_cyl0"], B0, b)
    # arm の子（arm の回転は boom の回転に足す）
    def onarm(p): return w(w(p, P["arm"], ar), B0, b)
    a1 = onarm(P["arm_cyl1"]); k0 = onarm(P["bucket_cyl0"]); lv = onarm(P["lever"]); bkp = onarm(P["bucket"])
    l1_0 = np.array(a["link_pivot"][1:])
    l1 = onarm(w(l1_0, P["bucket"], bk))
    tip0 = np.array(a["tip"][1:]); LV = a["lever_len"]
    # 2 つの解のうち、0 度で元の tip に近いほう
    s = 1 if np.linalg.norm(circ(P["lever"], LV, l1_0, a["link_len"], 1) - tip0) < np.linalg.norm(circ(P["lever"], LV, l1_0, a["link_len"], -1) - tip0) else -1
    tp = circ(lv, LV, l1, a["link_len"], s)
    if tp is None: return None
    return dict(boom=(P["boom_cyl0"], c1), arm=(a0, a1), bucket=(k0, tp), arm_pin=arm0)


def limits(index, parts, piv, alist):
    """シリンダの長さの範囲: 筒（cyl0）と棒（cyl1）の、ピンから先の長さ lt・lr で、lt+100（縮みきり: 棒の目玉の分）〜 lt+lr-200（棒を 200 残す）"""
    rng = {}
    for c, (b, r) in CYL.items():
        pb, pr = piv[b], piv[r]; axis = (pr - pb) / np.linalg.norm(pr - pb)
        tube = parts[b][0] or alist[0]["_tube"]
        lt = (np.concatenate(tube).reshape(-1, 3) - pb) @ axis
        rod = parts[r][0] or alist[0]["_rod"]
        lr = (np.concatenate(rod).reshape(-1, 3) - pr) @ (-axis)
        rng[c] = (lt.max() + 100, lt.max() + lr.max() - 200)
    out = {}
    for nm in ("boom", "arm", "bucket"):
        ok = []
        for t in range(-160, 161):
            good = True
            for a in alist:
                k = kin(index, {nm: t}, a)
                if k is None: good = False; break
                p0, p1 = k[nm]; L = np.linalg.norm(p1 - p0)
                if not rng[nm][0] <= L <= rng[nm][1]: good = False; break
                if nm == "boom" and k["arm_pin"][1] < ARM_PIN_Z: good = False; break
            ok.append(good)
        ts = np.arange(-160, 161)[np.array(ok)]
        # 0 度を含むひと続きの範囲
        lo = hi = 0
        while lo - 1 in ts: lo -= 1
        while hi + 1 in ts: hi += 1
        cap = CAP.get(nm, (-180, 180))
        out[nm] = (int(max(lo, cap[0])), int(min(hi, cap[1])))
    return out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
