"""段階 68 の事後（判定に使わない・Codex round-81 の推奨 2）：実際の分け方で、風車ごとの m に使った行が、どの月から来ているかを数える。当てはめはしない。使う行の決まりは 193 の rise() と同じ（自分が使え・もう片方の群の半分以上が使え・風向きがある）。
使い方：.venv/bin/python -I 実験/197_段階68の事後_月ごとの使えた行.py <配列2 のフォルダ> <本番の CSV> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m193", os.path.join(HERE, "193_改修の済んだ群と途中の群.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
folder, path, out = sys.argv[1:4]
D = Z.H.load(folder, range(2016, 2025))
d, raw = np.isfinite(Z.H.farm_direction(D["yaw"], D["ok"])), D["ok"]
ok = Z.masked(raw, Z.works())
q = pd.read_csv(path, dtype={"分け方": str, "組": str, "窓": str})
q = q[(q["種類"] == "群") & (q["分け方"] == "0")].set_index(["i", "窓"])
R, lost = {}, {}
for t in (*Z.A, *Z.B):
    i, J = Z.H.T.index(t), [Z.H.T.index(u) for u in (Z.B if t in Z.A else Z.A)]
    R[t] = {}
    for name, first, n in (("基準", "2021-07", 12), ("2022-10", "2022-10", 5), ("2023-10", "2023-10", 5)):
        use = lambda o, s: int((o[s][:, i] & (2 * o[s][:, J].sum(1) >= len(J)) & d[s]).sum())
        m = [np.datetime64(first, "M") + k for k in range(n)]
        R[t][name] = {str(v): use(ok, Z.cut(Z.months(str(v), 1))) for v in m}
        want = int(q.loc[(t, "2022-10"), "基準の行"]) if name == "基準" else int(q.loc[(t, name), "窓の行"])
        if sum(R[t][name].values()) != want:
            raise SystemExit(f"止める：行の数が、計算の時と違う {t} {name} {sum(R[t][name].values())} {want}")
        if name == "2022-10" and t in Z.A:
            lost[t] = use(raw, Z.cut(Z.months("2022-10", 5))) - want
few = {w: {t: {m: n for m, n in R[t][w].items() if n < 1000} for t in R if any(n < 1000 for n in R[t][w].values())} for w in ("基準", "2022-10", "2023-10")}
share = {w: {m: [round(float(np.median([R[t][w][m] for t in s]))) for s in (Z.A, Z.B)] for m in R["T01"][w]} for w in R["T01"]}
with open(out, "x", encoding="utf-8") as f:
    json.dump({"風車・窓・月ごとの行": R, "月ごとの中央値（A・B）": share, "1 か月に 1,000 行（約 7 日分）に満たない所": few, "作業の期間を外したために、窓 1 から減った行": {t: n for t, n in lost.items() if n}}, f, ensure_ascii=False, indent=1)
for k, v in share.items(): print(k, v)
print("1,000 行に満たない所", few)
print("作業の期間を外して減った行", {t: n for t, n in lost.items() if n})
