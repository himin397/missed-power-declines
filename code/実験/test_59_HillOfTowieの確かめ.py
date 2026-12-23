"""59 の試験。計算する期間の組み方・閾値・集計を、実データの値を読まずに確かめる"""
import importlib.util
import json
import os
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m59", os.path.join(HERE, "59_HillOfTowieの確かめ.py"))
C = importlib.util.module_from_spec(s)
s.loader.exec_module(C)
H = C.H
res = []


def check(name, cond, note=""):
    res.append(bool(cond))
    print("通過" if cond else "★失敗", name, note)


J, W = C.plan(), C.works()
end = lambda j: j[1] + j[2]                                    # 比べる期間の次の月
bend = lambda j: j[3] + j[4]
m = lambda x: np.datetime64(x, "M")
check("作業の表は 21 基・T13 が一番早い", len(W) == 21 and min(W, key=lambda k: W[k][0]) == C.T13 and W[C.T13] == ("2021-09-23", "2021-09-29"))
check("設計の揺れは 2017〜2018 年の中", all(j[1] >= m("2017-01") and end(j) <= m("2019-01") for j in J["設計の揺れ"]))
check("確かめは 2019-01〜2021-08 の中", all(j[1] >= m("2019-01") and end(j) <= m("2021-09") for j in J["確かめ"]))
check("確かめの決める期間は、直前の 12 か月", all(bend(j) == j[1] and j[4] == 12 for j in J["確かめ"]))
ov = {}
for j in J["確かめ"]:
    ov.setdefault((j[0], j[2]), []).append((j[1], end(j)))
check("確かめの比べる期間は、同じ長さの中で重ならない", all(b[0] >= a[1] for v in ov.values() for a, b in zip(sorted(v), sorted(v)[1:])))
check("期間の数：1 か月 32・3 か月 10・6 か月 5・12 か月 2", {w: len(v) for (i, w), v in ov.items() if i == 0} == {1: 32, 3: 10, 6: 5, 12: 2})
r = J["T13の改修"]
first = min(np.datetime64(W[i][0]) for i in range(21) if i != C.T13)
check("T13 の比べる期間は、作業の後・ほかの風車の作業の前", all(np.datetime64(j[1], "D") > np.datetime64(W[C.T13][1]) and np.datetime64(end(j), "D") <= first for j in r), str(first))
check("残りの 20 基の時は T13 を相手から外す・T13 の時は外さない", all(j[5] == (() if j[0] == C.T13 else (C.T13,)) for j in r))
last = max(np.datetime64(v[1]) for v in W.values())
b = J["全基の改修の後"]
check("全基の改修の後の期間は、最後の作業の後・TuneUp（2024-03-14）の前", all(np.datetime64(j[1], "D") > last and np.datetime64(end(j), "D") <= np.datetime64("2024-03-14") for j in b), str(last))
check("決める期間①は T13 の作業の月まで・②は T13 の後でほかの作業の前",
      {(str(j[3]), str(bend(j))) for j in b} == {("2020-10", "2021-10"), ("2021-10", "2022-07")})
g = J["離れた年どうしの揺れ"]
check("離れた年の揺れは、②③と同じ作り（始まりの差・長さ）で、変化の無い期間だけ", {(int((j[1] - j[3]).astype(int)), j[4], j[2]) for j in g} == {(36, 12, 5), (24, 9, 5)}
      and {(int((j[1] - j[3]).astype(int)), j[4], j[2]) for j in b} == {(36, 12, 5), (24, 9, 5)} and all(end(j) <= m("2021-09") for j in g))

rng = np.random.default_rng(3)
sd = dict(zip(H.T, np.linspace(0.004, 0.02, 21)))


def fake(cuts, w, k=(0.0,), shift=None):
    rows = []
    for c in cuts:
        for t in H.T:
            e = rng.normal(0, sd[t]) + (shift or {}).get(t, 0.0)
            rows += [{"turbine": t, "cut": str(c), "W": w, "base": "", "bW": 12, "k": q, "e": (1 + e) * (1 + q) - 1, "sens": 1.0, "n_e": 9999, "n_b": 9999, "share": 0.8} for q in k]
    return pd.DataFrame(rows)


D = fake(C.cuts("2017-01", "2019-01", 1), 1)
t = C.thresholds(D)
check("風車ごとの閾値は、揺れの大きい風車で大きい", t["風車ごと"][0]["T21"] > 1.8 * t["風車ごと"][0]["T01"] and t["風車ごと"][2] == "年を分けた尺度")
check("全基で同じ閾値は、設計の揺れの 5% 点", t["全基で同じ"][0].nunique() == 1 and abs((D["e"] < -t["全基で同じ"][0].iloc[0]).mean() - 0.05) < 0.005)
new = fake([m("2030-01") + k for k in range(400)], 1)
fa = {h: (new["e"] < -new["turbine"].map(v[0])).mean() for h, v in t.items()}
check("知らない期間での誤報が 5% 前後", all(0.03 < v < 0.08 for v in fa.values()), str({k: round(v, 3) for k, v in fa.items()}))
check("高い側も同じ", all(0.03 < (new["e"] > new["turbine"].map(v[1])).mean() < 0.08 for v in t.values()))
D2 = D[~((D["turbine"] == "T16"))]
check("設計の行が無い風車は、全体の尺度になる", np.isclose(C.scale(D2)["T16"], np.sqrt((D2["e"] ** 2).mean())))
check("境が少ない時は、同じ期間の尺度と書く", C.thresholds(fake([m("2017-01"), m("2018-01")], 12))["風車ごと"][2] == "同じ期間の尺度")
x = fake([m("2019-01"), m("2019-02"), m("2019-03")], 1, C.KS)
A = C.rates(x, {1: t})
z = A[(A["閾値"] == "全基で同じ")].set_index("入れた低下")
man = (x[x["k"] == -0.02]["e"] < -t["全基で同じ"][0].iloc[0]).mean()
check("割合は手の計算と同じ・低下が大きいほど増える・0% は誤報と同じ", np.isclose(z.loc[0.02, "割合"], man) and z["割合"].is_monotonic_increasing
      and z.loc[0.0, "警報"] == (x[x["k"] == 0]["e"] < -t["全基で同じ"][0].iloc[0]).sum())
check("Wilson の区間：0/73 の上限が 5%・0 回でも上限は 0 でない", C.wilson(0, 73)[1] <= 0.05 < C.wilson(0, 72)[1] and C.wilson(0, 5)[1] > 0.4)
w3 = lambda p, n, t=21, c=10: C.say({"行": C.wilson(p, n), "風車": C.wilson(p, t), "時期": C.wilson(p, c)})
check("誤報の言い方：21 基 × 10 時期で 0 件でも、条件なしの「5% 以下」とは言わない", w3(0, 210) == "5% 以下（行が独立なら）" and w3(0, 210, 80, 80) == "5% 以下")
check("誤報の言い方：超えた時・どちらとも言えない時", w3(0.5, 210) == "5% を超えた" and w3(0.10, 210) == "5% を超えた（行が独立なら）" and w3(0.05, 210) == "5% 以下とも超えたとも言えない")
x = fake(C.cuts("2019-01", "2021-09", 1), 1, C.KS)
A = C.rates(x, {1: t})
v = C.seen(A, x, {1: t}, {1: D})
k = v["W1_全基で同じ"]["8割が警報になる低下%（細かく）"] / 100
z = x[x["k"] == 0]
check("8 割が警報になる低下：入れ直すと、ちょうど 8 割が警報になる", abs(((1 + z["e"]) * (1 - k) - 1 < -t["全基で同じ"][0].iloc[0]).mean() - 0.8) < 0.01)
check("見える大きさは、誤報と同じ並びに書く", all("誤報%" in q and "見える大きさ%（入れた大きさの中で）" in q for q in v.values()))
bad = x.assign(e=-0.02)                                        # Codex の例：全部が −2% なら、誤報も検知も 100%
B = C.rates(bad, {1: {"全基で同じ": (pd.Series(0.01, index=H.T), pd.Series(0.01, index=H.T), "")}})
q = C.seen(B, bad, {1: {"全基で同じ": (pd.Series(0.01, index=H.T), pd.Series(0.01, index=H.T), "")}}, {1: D})["W1_全基で同じ"]
check("誤報が目標を超えた時は「見える大きさ」と書かない", q["誤報の言い方"] == "5% を超えた" and not any(n.startswith("見える大きさ") for n in q))
o = C.off_periods()
check("T13 の使わない期間は 2021-09-23〜30（月の終わりまで）", o[C.T13] == ("2021-09-23", "2021-09-30"))
B1 = H.months("2020-10", 12)[0]
okm = H.mask_works(np.ones((H.slot("2021-11-01"), 21), bool), {C.T13: o[C.T13]})
check("T13 の改修の前を決める期間に、改修の後の行が 1 つも無い", okm[B1, C.T13].sum() == len(B1) - 8 * 144 and not okm[H.slot("2021-09-23"):H.slot("2021-10-01"), C.T13].any() and okm[H.slot("2021-10-01"), C.T13])

with tempfile.TemporaryDirectory() as d:
    R = {"設計の揺れ": pd.concat([fake(C.cuts("2017-01", "2019-01", w), w) for w in (1, 3, 6, 9, 12)]),
         "確かめ": pd.concat([fake(C.cuts("2019-01", "2021-09", w, w), w, C.KS) for w in C.WS]),
         "T13の改修": pd.concat([fake([m("2021-10")], w, shift={"T13": 0.06}) for w in (1, 3, 6, 9)]),
         "全基の改修の後": pd.concat([fake([m("2023-10")], 5).assign(base="2020-10", bW=12), fake([m("2023-10")], 5, shift={"T13": -0.06}).assign(base="2021-10", bW=9)]),
         "離れた年どうしの揺れ": pd.concat([fake([m("2019-10"), m("2020-10")], 5), fake([m("2018-10")], 5).assign(bW=9)])}
    so, sys.stdout = sys.stdout, open(os.devnull, "w")
    C.report(R, d)
    sys.stdout = so
    S = json.load(open(os.path.join(d, "数字.json"), encoding="utf-8"))
    check("報告：入れた +6% を T13 だけで拾い、戻りも符号が合う", S["T13_W6"]["超えた"]["風車ごと"] and 3 < S["T13_W6"]["e%"] < 9 and S["T13_W6"]["同じ時期の残り"]["n"] == 20
          and S["T13_W6"]["90%区間%（設計の揺れの 5%・95% 点を引いたもの）"]["風車ごと"][0] < S["T13_W6"]["e%"] < S["T13_W6"]["90%区間%（設計の揺れの 5%・95% 点を引いたもの）"]["風車ごと"][1]
          and S["2023-10〜2024-02_対_2021-10から9か月"]["T13のe%"] < -3 and abs(S["2023-10〜2024-02_対_2020-10から12か月"]["T13のe%"]) < 4)
print(f"{sum(res)}/{len(res)}")
sys.exit(not all(res))
