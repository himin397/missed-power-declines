"""段階 79 の数え直し：zip から、243・244 を読み込まずに、別の書き方で、主の答えと補助を作り直して照らす。
共通なのは、回帰の道具（scikit-learn の同じ設定）と、取り決めの定義。使い方：.venv/bin/python -I 実験/246_….py <zip> <244 の JSON> <組の語：VG か Pitch Angle>"""
import csv
import io
import json
import math
import os
import statistics
import sys
import zipfile
from collections import defaultdict
from datetime import datetime

os.environ["OMP_NUM_THREADS"] = "4"
import numpy as np
from scipy.special import stdtr, stdtrit
from sklearn.ensemble import HistGradientBoostingRegressor


def read(path, word):
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(f"({word} Pair).csv"))
        R = csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig")))
        out = []
        for r in R:
            r = {k.replace(" ", ""): v for k, v in r.items()}
            g = lambda k: float(np.round(float(r[k]), 6))                 # 丸めの決まり＝numpy の round（取り決め 2 節）
            a = math.radians(g("D"))
            out.append((datetime.strptime(r["time"], "%m/%d/%Y %H:%M"), int(r["upgradestatus"]), g("y_test(normalized)"), g("y_ctrl(normalized)"), float(np.round(math.sin(a), 6)), float(np.round(math.cos(a), 6)), g("V"), g("rho"), g("S"), g("I")))
    return out


def learn(x, y):
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y)


def look(rows, cols, target=2, zero=None):
    """行ごとの（日, 印, 実際, 見込み）"""
    first = zero or rows[0][0].date()
    day = [(r[0].date() - first).days for r in rows]
    x, y = np.array([[r[c] for c in cols] for r in rows]), np.array([r[target] for r in rows])
    f = [None] * len(rows)
    old = [i for i, r in enumerate(rows) if r[1] == 0]
    part = defaultdict(list)
    for i in old:
        part[day[i] // 5 % 10].append(i)
    for k, mine in part.items():
        rest = [i for i in old if day[i] // 5 % 10 != k]
        for i, v in zip(mine, learn(x[rest], y[rest]).predict(x[mine])):
            f[i] = v
    new = [i for i, r in enumerate(rows) if r[1] == 1]
    for i, v in zip(new, learn(x[old], y[old]).predict(x[new])):
        f[i] = v
    return [(day[i], rows[i][1], y[i], f[i]) for i in range(len(rows))]


def answer(L, days=None):
    start = min(d for d, s, _, _ in L if s == 1)
    side = {0: [r for r in L if r[1] == 0], 1: [r for r in L if r[1] == 1 and (days is None or r[0] - start < days)]}
    ratio = {s: math.fsum(r[2] for r in v) / math.fsum(r[3] for r in v) for s, v in side.items()}
    out = {"D": ratio[1] / ratio[0] - 1}
    for name, width in {"10 分": 0, "1 日": 1, "7 日": 7, "14 日": 14}.items():
        var, n = 0, {}
        for s, v in side.items():
            whole, low, box = math.fsum(r[3] for r in v), min(r[0] for r in v), defaultdict(list)
            top = max(1, (max(r[0] for r in v) - low + 1) // width) if width else 0          # 半端な終わりの日は、最後のまとまりへ
            for i, r in enumerate(v):
                box[i if width == 0 else min((r[0] - low) // width, top - 1)].append(r[2] - ratio[s] * r[3])
            n[s] = len(box)
            if n[s] > 1:
                var += n[s] / (n[s] - 1) * math.fsum((math.fsum(b) / whole / ratio[s]) ** 2 for b in box.values())
        if min(n.values()) < 2:
            out[name] = None
            continue
        se = math.sqrt(var) * ratio[1] / ratio[0]
        out[name] = {"SE": se, "後の単位": n[1], "p": float(stdtr(n[1] - 1, -out["D"] / se))}
    return out


def main(path, js, word):
    J, rows, bad, n = json.load(open(js, encoding="utf-8")), read(path, word), [], 0

    def same(where, a, b):
        nonlocal n
        n += 1
        if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-9):
            bad.append((where, a, b))
    same("前の行", J["前の行"], sum(r[1] == 0 for r in rows))
    same("後の行", J["後の行"], sum(r[1] == 1 for r in rows))
    sets = {"対照と気象塔": (3, 4, 5, 6, 7, 8, 9), "対照と風向き": (3, 4, 5), "気象塔だけ": (4, 5, 6, 7, 8, 9)}
    mine = {}
    for way, cols in sets.items():
        L = look(rows, cols)
        for span, days in {"全部": None, "はじめの 14 日": 14, "はじめの 35 日": 35}.items():
            mine[f"{way}・{span}"] = answer(L, days)
    mine["対照の 1 基・気象塔だけ"] = answer(look(rows, sets["気象塔だけ"], 3))
    pile = defaultdict(lambda: ([], []))
    for r in rows:
        if r[1] == 0:
            pile[math.floor(r[6])][0].append(r[2])
            pile[math.floor(r[6])][1].append(r[3])
    half = {b: tuple(statistics.median(x) / 2 for x in p) for b, p in pile.items() if len(p[0]) >= 30}
    stay = [r for r in rows if math.floor(r[6]) not in half or (r[2] >= half[math.floor(r[6])][0] and r[3] >= half[math.floor(r[6])][1])]
    mine["止まっていた行を外す"] = answer(look(stay, sets["対照と風向き"], zero=rows[0][0].date()))
    for s, side in ((0, "前"), (1, "後")):
        same("外した行 " + side, J["外した行"][side], sum(r[1] == s for r in rows) - sum(r[1] == s for r in stay))
    extra = set(J) - set(mine) - {"組", "前の行", "後の行", "判定", "補助：対照と気象塔での同じ判定", "補助：止まっていた行を外した同じ判定", "外した行", "札：対照が動いた疑い", "はっきり見えた"}
    if extra:
        bad.append(("知らない項目", sorted(extra), None))
    for k, m in mine.items():
        same(k + " D", J[k]["D"], m["D"])
        for u in ("10 分", "1 日", "7 日", "14 日"):
            for q in ("SE", "後の単位", "p"):
                if q == "後の単位" and m[u] is None:
                    continue
                same(f"{k} {u} {q}", J[k][u][q], None if m[u] is None else m[u][q])
    ans = {}
    for key, way in (("判定", "対照と風向き・全部"), ("補助：対照と気象塔での同じ判定", "対照と気象塔・全部"), ("補助：止まっていた行を外した同じ判定", "止まっていた行を外す")):
        m = mine[way]
        p = {"判定 1": m["7 日"]["p"], "厳しい側": float(stdtr(m["7 日"]["後の単位"] - 1, -m["D"] / m["7 日"]["SE"] / 1.25)), "判定 2": m["10 分"]["p"]}
        for name, x in p.items():
            same(key + name, J[key][name]["p"], x)
            ans[key, name] = ("はい" if x < 0.05 else "いいえ", 0.03 <= x <= 0.10)
            n += 1
            if (J[key][name]["答え"], J[key][name]["境目"]) != ans[key, name]:
                bad.append((key + name, J[key][name], x))
        for sign, k in ((-1, 0), (1, 1)):
            same(key + " 幅", J[key]["90% の幅"][k], m["D"] + sign * float(stdtrit(m["7 日"]["後の単位"] - 1, 0.95)) * m["7 日"]["SE"])
    p = mine["対照の 1 基・気象塔だけ"]["7 日"]["p"]
    same("札", J["札：対照が動いた疑い"]["両側 p"], 2 * min(p, 1 - p))
    flag = 2 * min(p, 1 - p) < 0.05
    clear = ans["判定", "判定 1"] == ("はい", False) and ans["判定", "厳しい側"][0] == "はい" and not flag and ans["補助：対照と気象塔での同じ判定", "判定 1"][0] == "はい" and ans["補助：止まっていた行を外した同じ判定", "判定 1"][0] == "はい"
    n += 2
    if J["札：対照が動いた疑い"]["付く"] != flag or J["はっきり見えた"] != clear:
        bad.append(("札か、はっきり見えた", J["はっきり見えた"], clear))
    print(f"数え直し {n - len(bad)}/{n}", bad[:6])
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main(*sys.argv[1:])
