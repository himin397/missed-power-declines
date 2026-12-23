"""実験/232 の試験（作り物のデータ）。使い方：.venv/bin/python -I 実験/test_232_短い手順の候補.py"""
import contextlib
import importlib.util
import io
import json
import os
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m232", os.path.join(HERE, "232_短い手順の候補.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
bad, done = [], 0


def ck(name, ok):
    global done
    done += 1
    if not ok:
        bad.append(name)
        print("×", name)


g = np.random.default_rng(0)
n = 9000
base = 900 + 500 * np.sin(np.arange(n) / 90) + g.normal(0, 40, n)
p = np.column_stack([base * (1 + .03 * j) + g.normal(0, 15, n) for j in range(6)])
ok, d = np.ones(p.shape, bool), (np.arange(n) / 25) % 360
a, b = np.arange(0, 6000), np.arange(6000, n)
e, k = M.deviation(p, ok, d, 2000.0, 2, a, b)
ck("ずれ：何も無ければ 0 に近い", abs(e[0]) < .004 and k == 3000)
ck("ずれ：入れた分だけ下がる（全部が定格より下）", all(abs((1 + e[q]) / (1 + e[0]) - (1 - q)) < 1e-12 for q in M.DROPS))
q = p.copy()
q[6000:, 2] *= .95
ck("ずれ：実際に下げても、同じだけ下がる", abs(M.deviation(q, ok, d, 2000.0, 2, a, b)[0][0] - e[.05]) < 1e-12)
e2 = M.deviation(p, ok, d, 1000.0, 2, a, b)[0]
ck("ずれ：定格の近くの行は下げない", e2[.05] > e[.05] + .005)
ck("ずれ：行が足りなければ空", np.isnan(M.deviation(p, ok, d, 2000.0, 2, a, b[:399])[0][0]) and np.isfinite(M.deviation(p, ok, d, 2000.0, 2, a, b[:400])[0][0]))
o2 = ok.copy()
o2[6000:6100, 2] = False
o2[6200:6300, 3:] = False
ck("ずれ：使えない行と、相手が半分に満たない行は外す", M.deviation(p, o2, d, 2000.0, 2, a, b)[1] == 2800)
ck("区切りの頭：3 か月ごと・終わりを越えない", M.starts("Kel", 12)[:2] == ["2018-01", "2018-04"] and M.starts("Kel", 12)[-1] == "2024-01" and M.starts("Hill", 12)[-1] == "2020-07")

T = pd.DataFrame([{"発電所": s, "学ぶ": 6, "比べる": 6, "始まり": x, "風車": i, "e0": v} for s, k in (("Hill", 20), ("Pen", 10)) for x in ("2018-01", "2018-04") for i, v in enumerate(np.linspace(-.01, .01, k) + (.02 if x == "2018-04" else 0))])
c = M.center(T)
ck("中央値：窓ごと（全体が動いても 0 に寄せる）", abs((c["e0"] - c["m"]).groupby([c["発電所"], c["始まり"]]).median()).max() < 1e-12)
ck("ばらつき：中央値からの離れの中央値", abs(c[(c["発電所"] == "Hill")]["s"].iloc[0] - 1.4826 * np.median(np.abs(np.linspace(-.01, .01, 20)))) < 1e-12)
ck("4 基に満たない窓は使わない", len(M.center(T[T["風車"] < 3])) == 0)
v = M.score(c, "e0", "一律", .01)
ck("線：4 か所を同じ重みで平均した割合になる", abs(np.mean(list(M.shares(c, v, M.line(c, v, .10)).values())) - .10) <= .051 and np.mean(list(M.shares(c, v, M.line(c, v, .10)).values())) <= .10 + 1e-12)
low = c.assign(e0=c["e0"].where(c["風車"] != 3, c["e0"] - .05))
ck("点数：下がるほど大きい", all((M.score(low, "e0", k, .01) >= M.score(c, "e0", k, .01) - 1e-15).all() for k in M.RULES))
ck("両方：2 つの小さい方", np.allclose(M.score(c, "e0", "両方", .01), np.minimum(M.score(c, "e0", "ばらつき", .01), M.score(c, "e0", "一律", .01) / .01)))

rng = np.random.default_rng(3)
rows = []
for s in M.A.SITES:
    for L, S in M.PLANS:
        for x in ("2018-01", "2018-04", "2018-07"):
            for i in range(12):
                z = rng.normal(0, .008 if L < 12 else .004)
                rows.append({"発電所": s, "始まり": x, "学ぶ": L, "比べる": S, "風車": i, "行": 5000, "e0": z, **{f"e{k}": (1 + z) * (1 - k / 100) - 1 for k in (2, 3, 5)}})
f = tempfile.mkdtemp(prefix="t232_")
pd.DataFrame(rows).to_csv(os.path.join(f, "a.csv"), index=False)
with contextlib.redirect_stdout(io.StringIO()):
    M.choose(os.path.join(f, "a.csv"), os.path.join(f, "a.json"))
R = json.load(open(os.path.join(f, "a.json"), encoding="utf-8"))
ck("選ぶ：組 4 × 線 3 × 割合 2", len(R) == 24)
get = lambda L, rate: next(r for r in R if r["学ぶ"] == L and r["線の作り方"] == "一律" and r["警報の割合"] == rate)["見つける割合（4 か所の平均）［2・3・5%］"]
ck("選ぶ：散らばりの小さい組の方がよく見つける・大きい低下ほど見つける", get(12, .02)[1] > get(6, .02)[1] and get(6, .02)[2] > get(6, .02)[0])
print(f"{done - len(bad)}/{done}")
raise SystemExit(bool(bad))
