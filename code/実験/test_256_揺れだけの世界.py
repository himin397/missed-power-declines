"""256 の試験：255 と同じ世界になるか・手計算と合うか・壊れた入力で止まるか。使い方：.venv/bin/python -I 実験/test_256_揺れだけの世界.py <結果/生 のフォルダ> [段階 80 の出力フォルダ]"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m256", os.path.join(HERE, "256_揺れだけの世界を実際と比べる.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
ok = []


def check(name, got):
    ok.append(bool(got))
    print("OK " if got else "NG ", name)


lims = {s: M.A.limits(s, sys.argv[1])[0].sort_index().to_numpy(float) for s in M.A.SITES}
same = {s: v / M.W.Z99 for s, v in lims.items()}
for j, (L, d, r, kind) in enumerate(((365, .03, .23, "同じ"), (91, .02, 1.0, "指数分布"), (M.F.END, .1, .05, "同じ"))):
    a = M.Q.case((L, d, r, kind, 40, lims, 7 + j))
    b = M.case((L, d, r, kind, 40, lims, same, M.Q.SEED, 7 + j))
    check(f"揺れを閾値 ÷ 2.33 にすると、255 と同じ数（{L}・{d}・{r}・{kind}）", a == b)
one_site = M.case((365, .03, .23, "同じ", 40, lims, {**same, "Ama": same["Ama"] * .7}, M.Q.SEED, 7))
base = M.Q.case((365, .03, .23, "同じ", 40, lims, 7))
check("洋上の揺れだけを変えると、陸上の数は変わらず、4 か所の数が変わる", one_site["陸上 3 か所"] == base["陸上 3 か所"] and one_site["4 か所"] != base["4 か所"])
if len(sys.argv) > 2:                                                          # 段階 80 の出力があれば：前の率の表で付け直した札が、面.json の札と同じか
    import json
    rd = lambda f: json.load(open(os.path.join(sys.argv[2], f), encoding="utf-8"))
    face, T = rd("面.json"), M.tags(rd("面.json"), rd("作り物_率の表.json"))
    diff = [k for c, v in face["升目"].items() for p in M.Q.BELLS for j, (how, t) in enumerate((("全部", v["上限"][p]["札"]), ("増えた分", v["上限"][p]["増えた分だけで数えた時の札"]))) for k in [f"{c}｜{p}｜{how}"]
            if {q: T[k][q] for q in ("札", "境目", "いちばん高い割合")} != {q: t[q] for q in ("札", "境目", "いちばん高い割合")} or T[k]["世界から読んだ上限"] != v["上限"][p]["世界から読んだ上限［全部・増えた分］"][j]]
    check("前の率の表では、64 の札が面.json と同じ", len(T) == 64 and not diff)
big = M.case((365, .03, .23, "同じ", 40, lims, {s: v * 2 for s, v in same.items()}, M.Q.SEED, 7))
check("揺れを 2 倍にすると、警報が増える", big["4 か所"]["警報の真ん中"] > M.Q.case((365, .03, .23, "同じ", 40, lims, 7))["4 か所"]["警報の真ん中"])

e = M.noise(np.random.default_rng(1), np.full(400000, 2.0), 12)
check("揺れの大きさは sig のとおり", abs(e.std() - 2) < .02)
check("隣の窓の相関は 0.5", abs(np.corrcoef(e[:, 1:].ravel(), e[:, :-1].ravel())[0, 1] - .5) < .02)
one = {"A": np.ones(400)}
k = M.null(np.random.default_rng(2), one, {"A": np.full(400, 1 / 2.33)}, {"A": 1}, 300)["A"]
check("1 窓の世界の警報は、Φ(−2.33)＝0.99% に合う", abs(k.mean() / 400 - .0099) < .0009)

site = "Kel"
n, x = len(lims[site]), len(M.A.windows(site))
g = np.zeros((n, x))
g[0, [2, 3, 5]] = -2 * lims[site][0]                                          # 続く 2 窓 ＋ 離れた 1 窓 ＝ 鳴った窓 3・警報 2
g[1, 0] = -lims[site][1]                                                      # ちょうど閾値 ＝ 鳴らない
rows = [{"site": site, "i": i, "x": f"w{j:02d}", "e": g[i, j]} for i in range(n) for j in range(x)]
B = pd.DataFrame(rows).sample(frac=1, random_state=3)                          # 行の順が変わっても同じ
v = M.real(B, {site: lims[site]})[site]
check("鳴った窓 3・警報 2・ちょうど閾値は鳴らない", (v["鳴った窓"], v["警報"], v["窓"]) == (3, 2, n * x))
want = np.r_[[-2.0] * 3, [-1.0], np.zeros(n * x - 4)]
check("SD は手計算と同じ", abs(v["SD"] - want.std(ddof=1)) < 1e-12)
for name, bad in (("行が足りない", B.iloc[1:]), ("NaN がある", B.assign(e=B["e"].where(B["x"] != "w01")))):
    try:
        M.real(bad, {site: lims[site]})
        check(f"{name}時は止まる", False)
    except SystemExit:
        check(f"{name}時は止まる", True)
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
