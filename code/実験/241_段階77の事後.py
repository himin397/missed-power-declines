"""段階 77 の事後の数え直し（Codex round-101 の重大 1・2・3 と推奨 9 を受けて。**結果を見た後。表から数えるだけで、計算は流し直さない。判定は変えない**）
1. 発電所ごとに警報を 2% 以下に抑える線での、実際の警報の件数と割合・見つける割合
2. 中国で、比べる期間をそろえた 6＋6（3 窓）と 12＋6（3 窓）
3. 見つけた組のうち、低下を入れる前から警報が出ていた組を分けた割合
4. 列の番号と、配布元の風車の番号の対応（中国・デンマーク）
使い方：.venv/bin/python -I 実験/241_段階77の事後.py <結果/生/段階77 のフォルダ> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

s = importlib.util.spec_from_file_location("m236", os.path.join(os.path.dirname(os.path.abspath(__file__)), "236_新しい4か所に1回だけ当てる.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
W, out = sys.argv[1:]
q = pd.read_csv(os.path.join(W, "ずれ.csv"))
main = q[(q["学ぶ"] == 6) & (q["外し方"] == "手順")]
m, L, R = M.marks(main), M.LINE, {}
own = {n: M.E.line(g, g["z0"], .02) for n, g in m.groupby("発電所")}
t = {n: [int((g["z0"] > own[n]).sum()), len(g), float((g["z0"] > own[n]).mean()), float((g["z3"] > own[n]).mean()), float((g["z5"] > own[n]).mean())] for n, g in m.groupby("発電所")}
R["1. 警報を 2% 以下に抑える線［警報の件数・組・割合・3%・5%］"] = {**t, "4 か所の平均［警報・3%・5%］": [float(np.mean([v[k] for v in t.values()])) for k in (2, 3, 4)]}
long = M.marks(q[(q["発電所"] == "China") & (q["学ぶ"] == 12) & (q["外し方"] == "手順")])
same = m[(m["発電所"] == "China") & m["始まり"].isin(["2020-07", "2020-10", "2021-01"])]
late = lambda g, k: {(str(np.datetime64(x, "M") + k), i) for x, i in zip(g["始まり"], g["風車"])}                  # 比べる期間の頭と風車
if late(same, 6) != late(long, 12):
    raise SystemExit("止める：比べる期間と風車の組がそろわない")
f = lambda g: [len(g), *(float((g[f"z{k}"] > L).mean()) for k in (0, 2, 3, 5))]
R["2. 中国［組・警報・2・3・5%］"] = {"6＋6・5 窓": f(m[m["発電所"] == "China"]), "6＋6・比べる期間をそろえた 3 窓": f(same), "12＋6・3 窓": f(long)}
new = {n: [float(((g[f"z{k}"] > L) & (g["z0"] <= L)).sum() / (g["z0"] <= L).sum()) for k in (3, 5)] for n, g in m.groupby("発電所")}
R["3. 低下を入れる前に警報の出ていない組だけで、見つける割合［3%・5%］"] = {**new, "4 か所の平均": [float(np.mean([v[k] for v in new.values()])) for k in (0, 1)]}
dk = [a + str(b) for a in "abcdef" for b in range(1, 8) if a + str(b) not in ("a1", "f6")]
R["4. 番号"] = {"中国": "列の番号 + 1 ＝ TurbID", "デンマーク（列の番号 → 配布元の名前）": {str(i): dk[i] for i in sorted({int(r["風車"]) for _, r in m[(m["発電所"] == "Denmark") & (m["z0"] > L)].iterrows()})}, "ブラジル": "列の番号 + 1 ＝ 配布元の Turbine の並び"}
with open(out, "x", encoding="utf-8") as h:
    json.dump(R, h, ensure_ascii=False, indent=1)
print(json.dumps(R, ensure_ascii=False, indent=1))
