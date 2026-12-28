# DXF のブロックの中のポリフェースメッシュと、モデル空間の INSERT を拾う（ezdxf を使わず、必要な所だけ読む）
#   read(path) → blocks {名前: [(頂点, 三角形, 色)]}, inserts [(ブロック名, 挿入点, 倍率, 回転)]
import numpy as np
def read(path):
    f = open(path, "rb"); pairs = iter(lambda: (f.readline(), f.readline()), (b"", b""))
    blocks, ins = {}, []; sec = blk = None; cur = None; ent = None; e = {}
    def flush():
        nonlocal cur
        if ent == "VERTEX" and cur is not None:
            fl = int(e.get(70, 0))
            if fl & 128 and fl & 64: cur["v"].append((float(e.get(10, 0)), float(e.get(20, 0)), float(e.get(30, 0))))
            elif fl & 128:
                q = [abs(int(e[k])) - 1 for k in (71, 72, 73, 74) if k in e and int(e[k]) != 0]
                for j in range(1, len(q) - 1): cur["f"].append((q[0], q[j], q[j + 1]))
        elif ent == "POLYLINE":
            cur = {"v": [], "f": [], "c": int(e.get(62, 256)), "lay": e.get(8, "")} if int(e.get(70, 0)) & 64 else None
        elif ent == "SEQEND" and cur is not None:
            if cur["f"]: blocks.setdefault(blk, []).append((np.array(cur["v"]), np.array(cur["f"]), cur["c"]))
            cur = None
        elif ent == "INSERT" and (blk is None or blk.lower().startswith("*model")):
            ins.append((e.get(2), (float(e.get(10, 0)), float(e.get(20, 0)), float(e.get(30, 0))), float(e.get(41, 1)), float(e.get(50, 0))))
        elif ent == "BLOCK": pass
    for a, b in pairs:
        try: code = int(a)
        except ValueError: continue
        val = b.strip().decode("utf-8", "replace")
        if code == 0:
            flush()
            ent, e = val, {}
            if val == "SECTION": sec = "?"
            elif val == "ENDBLK": blk = None
            elif val == "ENDSEC": sec = None
            continue
        if ent == "SECTION" and code == 2: sec = val
        if ent == "BLOCK" and code == 2: blk = val
        if code in (2, 8, 10, 20, 30, 41, 50, 62, 70, 71, 72, 73, 74) and code not in e: e[code] = val
    flush()
    return blocks, ins
if __name__ == "__main__":
    import sys, time, pickle
    for p in sys.argv[1:]:
        t = time.time(); B, I = read(p)
        print(p, "%.1fs" % (time.time() - t), "blocks", len(B), "inserts", len(I))
        for n, L in B.items(): print(" ", n, len(L), sum(len(x[1]) for x in L))
        for x in I: print("  INS", x)
        pickle.dump((B, I), open(p[:-4] + ".pkl", "wb"))
