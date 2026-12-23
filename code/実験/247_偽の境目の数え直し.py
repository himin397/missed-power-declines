"""段階 79：付ける前の中の偽の境目（下見_2.json）を、246 の部品（243・244 とは別の書き方）で作り直して照らす。選ぶ 6 つは、くじ（種 79）。
使い方：.venv/bin/python -I 実験/247_….py <zip> <下見_2.json>"""
import importlib.util
import json
import os
import random
import sys

s = importlib.util.spec_from_file_location("m246", os.path.join(os.path.dirname(os.path.abspath(__file__)), "246_渦発生器の数え直し.py"))
R = importlib.util.module_from_spec(s)
s.loader.exec_module(R)
COLS = {"対照と気象塔": (3, 4, 5, 6, 7, 8, 9), "対照と風向き": (3, 4, 5)}

J = json.load(open(sys.argv[2], encoding="utf-8"))["偽の境目"]
ALL = {w: [r for r in R.read(sys.argv[1], w) if r[1] == 0] for w in ("VG", "Pitch Angle")}      # 印 1 の行は、読んだ直後に捨てる
bad, n = [], 0
for k in random.Random(79).sample([i for i, r in enumerate(J) if r["組"] == "VG Pair"], 5) + random.Random(79).sample([i for i, r in enumerate(J) if r["組"] != "VG Pair"], 1):
    q, rows = J[k], ALL["VG" if J[k]["組"] == "VG Pair" else "Pitch Angle"]
    zero, a = rows[0][0].date(), q["始まり"]
    keep = []
    for r in rows:
        x = (r[0].date() - zero).days
        if a <= x < a + 56:
            keep.append((r[0], 1, *r[2:]))
        elif x < a - 7 or (x >= a + 63 and not q["前だけで学ぶ"]):
            keep.append(r)
    if keep[0][0].date() != zero:
        raise SystemExit("止める：日の数え始めがずれる")
    m = R.answer(R.look(keep, COLS[q["見込み"]]))
    for name, x, y in [("D", q["D"], m["D"])] + [(u + v, q[u][v], m[u][v]) for u in ("10 分", "1 日", "7 日", "14 日") for v in ("SE", "p", "後の単位")]:
        n += 1
        if abs(x - y) > 1e-9:
            bad.append((k, name, x, y))
    print(q["組"], q["見込み"], a, "前だけ" if q["前だけで学ぶ"] else "前後", f"D {100 * m['D']:+.3f}%")
print(f"数え直し {n - len(bad)}/{n}", bad[:4])
raise SystemExit(bool(bad))
