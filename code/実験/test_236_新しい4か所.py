"""実験/236 の試験（作り物のデータと、手元の 2 か所との照合）。使い方：.venv/bin/python -I 実験/test_236_新しい4か所.py [本体の場所（変異試験用）] [照合なし]"""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "236_新しい4か所に1回だけ当てる.py")
s = importlib.util.spec_from_file_location("m236", PATH)
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
bad, done = [], 0


def ck(name, ok):
    global done
    done += 1
    if not ok:
        bad.append(name)
        print("×", name)


def stops(f, *a):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            f(*a)
    except (SystemExit, FileExistsError) as e:
        return str(e) or "止まった"
    return ""


def farm(start, months, n=6, seed=0, step=10, yaw=False):
    g = np.random.default_rng(seed)
    t = np.arange(np.datetime64(start + "-01T00:00"), M.A.day(np.datetime64(start, "M") + months).astype("datetime64[m]"), np.timedelta64(step, "m"))
    k = np.arange(len(t))
    v = np.clip(8 + 3 * np.sin(k / 70) + g.normal(0, .3, len(t)), 3.5, 13)[:, None] + g.normal(0, .05, (len(t), n))
    p = np.minimum(v ** 3 * (1 + .02 * np.arange(n)), 1700) * g.normal(1, .02, v.shape)
    d = (k / 40) % 360
    return {"time": t.astype("datetime64[m]"), "power": p, "wind": v, "yaw": (d[:, None] + g.normal(0, 2, p.shape)) % 360 if yaw else np.empty(0), "dir": np.empty(0) if yaw else d}


# ---------- 窓 ----------
z = farm("2020-01", 13)
w = M.window(z, "2020-01", 6, 6)
ck("窓：学ぶ行は 6 か月・全部で 12 か月", w["cut"] == 182 * 144 and len(w["ok"]) == 366 * 144)
w2 = M.window(z, "2020-02", 6, 6)
ck("窓：始まりの月から", np.array_equal(w2["P"], z["power"][31 * 144:(31 + 366) * 144]))
gap = {k: (v[(z["time"] < np.datetime64("2020-04")) | (z["time"] >= np.datetime64("2020-05"))] if len(v) else v) for k, v in z.items()}
w3 = M.window(gap, "2020-01", 6, 6)
ck("窓：行が抜けていても、月は時刻で分ける", w3["cut"] == 152 * 144 and len(w3["ok"]) == 336 * 144)
q = {**z, "power": z["power"].copy()}
q["power"][100, 0], q["power"][101, 0], q["power"][-60 * 144, 1] = 0, .2 * q["power"][101, 0], .2 * q["power"][-60 * 144, 1]
u = M.window(q, "2020-01", 6, 6)["ok"]
v = M.window(q, "2020-01", 6, 6, False)["ok"]
ck("外す行：0 と、半分に満たない行", not u[100, 0] and not u[101, 0] and u[102, 0])
ck("外さない補助：0 だけ外す", not v[100, 0] and v[101, 0])
r = {**z, "power": z["power"].copy()}
r["power"][200 * 144:] *= .3
ck("外す行の中央値は、学ぶ期間だけから", M.window(r, "2020-01", 6, 6)["ok"][200 * 144:].mean() < .02)
ck("定格の推定：高い側 99.5% 点の中央値", abs(M.rated(z["power"][:w["cut"]]) - np.median(np.percentile(z["power"][:w["cut"]], 99.5, axis=0))) < 1e-9)
ck("定格の推定は、学ぶ期間だけから", M.window(r, "2020-01", 6, 6)["rated"] == w["rated"])
y = farm("2020-01", 13, yaw=True)
wy = M.window(y, "2020-01", 6, 6)
ck("風向き：風車の向きがあれば、使える風車の中央値", np.nanmax(np.abs((wy["d"] - (np.arange(len(wy["d"])) / 40) % 360 + 180) % 360 - 180)) < 8 and np.array_equal(w["d"], z["dir"][:len(w["d"])]))
x = M.plain(w, 2)
low = {**w, "P": w["P"].copy()}
low["P"][w["cut"]:, 2] *= .9
ck("回帰なし：何も無ければ 0 に近く、下げた分だけ下がる", abs(x) < .01 and abs((1 + M.plain(low, 2)) / (1 + x) - .9) < 1e-9)

# ---------- 仕事 ----------
A = tempfile.mkdtemp(prefix="t236_")
np.savez(os.path.join(A, "BrazilS.npz"), **farm("2013-08", 12))
M.init(A)
a = M.job(("BrazilS", "2013-08", 6, 6, 1, True))
b = M.window(dict(np.load(os.path.join(A, "BrazilS.npz"))), "2013-08", 6, 6)
e, n = M.E.deviation(b["P"], b["ok"], b["d"], b["rated"], 1, np.arange(b["cut"]), np.arange(b["cut"], len(b["ok"])))
ck("仕事：部品と同じ値", a["e0"] == e[0] and a["e3"] == e[.03] and a["行"] == n and a["e5"] < a["e3"] < a["e0"])
np.savez(os.path.join(A, "BrazilB.npz"), **farm("2013-08", 12, seed=9))
a2 = [M.job(("BrazilS", "2013-08", 6, 6, 1, False)), M.job(("BrazilB", "2013-08", 6, 6, 1, True)), M.job(("BrazilS", "2013-08", 6, 6, 1, True))]
ck("仕事：窓・発電所・外し方が変わったら、作り直す", a2[1]["e0"] != a["e0"] and a2[2] == a and a2[0]["外し方"] == "外さない" and a2[1]["定格の推定"] != a["定格の推定"])
J = M.plans({"China": 134, "Denmark": 40, "BrazilS": 20, "BrazilB": 32})
main = [j for j in J if j[2] == 6 and j[5]]
ck("仕事の一覧：670＋80＋20＋32 と、外さない補助・中国の 12＋6", len(main) == 802 and len(J) == 802 * 2 + 134 * 3 and all(j[0] == "China" for j in J if j[2] == 12))
end = {"China": "2022-01", "Denmark": "1993-07", "BrazilS": "2014-08", "BrazilB": "2014-08"}
ck("窓は、記録の終わりを越えない・3 か月ごと", all(np.datetime64(x, "M") + 12 <= np.datetime64(end[n], "M") for n, X in M.STARTS.items() for x in X) and all((np.datetime64(b, "M") - np.datetime64(a, "M")).astype(int) == 3 for X in M.STARTS.values() for a, b in zip(X, X[1:])))
ck("手順の値", (M.LEARN, M.SPAN, M.LINE, M.HIT, M.FALSE) == (6, 6, 2.5112, .50, .05))
ck("配列は、指紋が無ければ止まる", "指紋" in stops(M.arrays, A, os.path.join(A, "無い"), tempfile.mkdtemp()))
ck("配列は、空でないフォルダで止まる", "空でない" in stops(M.arrays, A, os.path.join(A, "BrazilS.npz"), A))
ck("計算は、出力があれば止まる", "既にある" in stops(M.compute, A, os.path.join(A, "BrazilS.npz")))


# ---------- 判定 ----------
def rows(sd=.004, seed=0, size=None):
    g, R = np.random.default_rng(seed), []
    size = size or {"China": 134, "Denmark": 40, "BrazilS": 20, "BrazilB": 32}
    for n, x, L, S, i, k in M.plans(size):
        e = g.normal(.01, sd)
        R.append({"発電所": n, "始まり": x, "学ぶ": L, "比べる": S, "外し方": "手順" if k else "外さない", "風車": i, "学ぶ行": 9000, "行": 9000, "定格の推定": 1500.0, "回帰なし": g.normal(0, .02), "e0": e, **{f"e{d}": (1 + e) * (1 - d / 100) - 1 for d in (2, 3, 5)}})
    return pd.DataFrame(R)


def judge(q):
    d = tempfile.mkdtemp(prefix="t236j_")
    q.to_csv(os.path.join(d, "a.csv"), index=False)
    with contextlib.redirect_stdout(io.StringIO()):
        M.decide(os.path.join(d, "a.csv"), os.path.join(d, "a.json"))
    return json.load(open(os.path.join(d, "a.json"), encoding="utf-8"))


Q = rows()
R = judge(Q)
ans = lambda R: list(R["判定"].values())
ck("判定：ばらつきが小さければ両方はい", ans(R)[:2] == [True, True] and ans(R)[2] == [False, False] and ans(R)[3] == [False] * 3)
T = R["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"]
g = Q[(Q["発電所"] == "BrazilB") & (Q["学ぶ"] == 6) & (Q["外し方"] == "手順")]
m = g["e0"].median()
sg = 1.4826 * (g["e0"] - m).abs().median()
mine = []
for i in range(len(g)):
    v = g["e0"].to_numpy().copy()
    v[i] = g["e3"].to_numpy()[i]
    c = np.median(v)
    mine.append(-(v[i] - c) / (1.4826 * np.median(np.abs(v - c))) > 2.5112)
X = R["m・s を下げる前のままにした時（段階 76 の数え方）"]["発電所ごと［窓×風車・警報・2・3・5%］"]["BrazilB"]
ck("割合：手で数えた値と同じ（下がった自分も m・s に入れる・入れない版は補助）", abs(T["BrazilB"][3] - np.mean(mine)) < 1e-12 and abs(X[3] - (-(g["e3"] - m) / sg > 2.5112).mean()) < 1e-12 and T["BrazilB"][0] == 32 and abs(T["BrazilB"][1] - (-(g["e0"] - m) / sg > 2.5112).mean()) < 1e-12)
ck("平均：4 か所を同じ重み", abs(R["手順"]["平均［警報・2・3・5%］"][2] - np.mean([v[3] for v in T.values()])) < 1e-12)
ck("判定 1：ばらつきが大きければいいえ", ans(judge(rows(.03)))[0] is False)
one = Q.copy()
one.loc[(one["発電所"] == "BrazilS") & (one["風車"] < 4), "e0"] -= .08
Ro = judge(one)
ck("判定 2：警報の平均が 5% を越えればいいえ・札 ②", ans(Ro)[1] is False and ans(Ro)[3][1] is True and Ro["手順"]["平均［警報・2・3・5%］"][0] > .05)
ck("警報の一覧：下げた 4 基が並ぶ", {r[2] for r in Ro["警報の出た風車（低下なし）"] if r[0] == "BrazilS"} >= {0, 1, 2, 3})
wide = Q.copy()
k = wide["発電所"] == "Denmark"
base = .01 + (wide.loc[k, "e0"] - .01) * 10
for d in (0, 2, 3, 5):
    wide.loc[k, f"e{d}"] = (1 + base) * (1 - d / 100) - 1
ck("札 ①：1 か所だけ見つけない時", ans(judge(wide))[3][0] is True)
hole = Q.copy()
hole.loc[(hole["発電所"] == "BrazilB") & (hole["風車"] < 4) & (hole["外し方"] == "手順"), [f"e{d}" for d in (0, 2, 3, 5)]] = np.nan
Rh = judge(hole)
ck("札 ③：値の無い風車が 1 割を越える時・分母から外れる", ans(Rh)[3][2] is True and Rh["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"]["BrazilB"][0] == 28)
ck("行の重なりで止まる", "重なり" in stops(judge, pd.concat([Q, Q.iloc[[5]]])))
ck("窓の抜けで止まる", "そろわない" in stops(judge, Q[(Q["発電所"] != "China") | (Q["始まり"] != "2020-07")]))
gone = Q.copy()
gone.loc[gone["発電所"] == "BrazilS", ["e0", "e2", "e3", "e5"]] = np.nan
Rg = judge(gone)
ck("発電所が丸ごと値なしなら、判定しない（平均を 3 か所に替えない）", ans(Rg)[:2] == [None, None] and Rg["落ちた窓"] == ["BrazilS 2013-08"] and Rg["ブラジル 2 か所を 1 つにまとめた 3 か所の平均［警報・2・3・5%］"] is None)
part = Q.copy()
part.loc[(part["発電所"] == "China") & (part["始まり"] == "2020-04") & (part["風車"] > 2), ["e0", "e2", "e3", "e5"]] = np.nan
Rp = judge(part)
ck("窓が 1 つ落ちたら、残りで数え、落ちた窓と札 ③ を出す", ans(Rp)[0] is True and Rp["落ちた窓"] == ["China 2020-04"] and ans(Rp)[3][2] is True and Rp["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"]["China"][0] == 536)
ck("値なしを「見つけない」に数えた割合", Rp["値なしを「見つけない」に数えた時［3%・5%］"]["China"][1] < .81 < Rp["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"]["China"][4])
R8 = judge(rows(.012, 5))
Rm = judge(rows(.0145, 6))
hm = Rm["手順"]["平均［警報・2・3・5%］"]
ck("判定 1 は 5% の割合で決まる（3% では線に届かない例）", hm[2] < .5 < hm[3] and ans(Rm)[0] is True)
xs = rows(.02, 8)
H1, H2 = judge(xs)["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"], judge(xs)["m・s を下げる前のままにした時（段階 76 の数え方）"]["発電所ごと［窓×風車・警報・2・3・5%］"]
ck("自分を入れると、小さい発電所ほど見つけにくい側に動く", all(H1[n][4] <= H2[n][4] for n in H1) and any(H1[n][4] < H2[n][4] for n in H1))
W3 = Rm["ブラジル 2 か所を 1 つにまとめた 3 か所の平均［警報・2・3・5%］"]
B = Rm["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"]
ck("3 か所の平均", abs(W3[3] - ((B["BrazilS"][4] + B["BrazilB"][4]) / 2 + B["China"][4] + B["Denmark"][4]) / 3) < 1e-12)
ck("警報の一覧の数は、警報の割合と合う", len(R8["警報の出た風車（低下なし）"]) == round(sum(v[0] * v[1] for v in R8["手順"]["発電所ごと［窓×風車・警報・2・3・5%］"].values())) > 3)
S = R8["95% の幅（風車の引き直し）"]["3%"]
ck("幅：平均を挟み、狭すぎない", S[0] < R8["手順"]["平均［警報・2・3・5%］"][2] < S[1] and .02 < S[1] - S[0] < .4)
ck("補助：4 つ・12＋6 は中国だけ", len(R["補助（判定は変えない）"]) == 4 and set(R["補助（判定は変えない）"]["12＋6 か月（中国だけ）"]["発電所ごと［窓×風車・警報・2・3・5%］"]) == {"China"})
ck("補助：回帰なしは、警報の平均を手順以下にそろえる", R["補助（判定は変えない）"]["回帰を使わない（警報の平均を手順にそろえた線）"]["平均［警報・2・3・5%］"][0] <= R["手順"]["平均［警報・2・3・5%］"][0] + 1e-9)

# ---------- 手元の 2 か所との照合（段階 76 の表に戻るか） ----------
if len(sys.argv) < 3:
    raw = os.path.join(HERE, "..", "結果", "生")
    old = pd.read_csv(os.path.join(raw, "段階76", "ずれ_記録なし.csv"))
    n = 0
    for site, x, I in (("Kel", "2020-04", range(6)), ("Hill", "2018-07", (0, 9, 20))):
        p, v, yaw = M.F.raw_arrays(site, raw)
        t = np.datetime64(M.A.SITES[site]["first"] + "T00:00") + np.arange(len(p)) * np.timedelta64(10, "m")
        w = M.window({"time": t, "power": p, "wind": v, "yaw": yaw, "dir": np.empty(0)}, x, 6, 6)
        o = old[(old["発電所"] == site) & (old["始まり"] == x) & (old["学ぶ"] == 6) & (old["比べる"] == 6)].set_index("風車")
        for i in I:
            e, k = M.E.deviation(w["P"], w["ok"], w["d"], w["rated"], i, np.arange(w["cut"]), np.arange(w["cut"], len(w["ok"])))
            n += abs(e[0] - o.loc[i, "e0"]) < 1e-9 and k == o.loc[i, "行"] and abs(e[.03] - o.loc[i, "e3"]) < 2e-3
    ck("段階 76 の表に戻る（Kelmarsh 6 基・Hill 3 基）", n == 9)
print(f"{done - len(bad)}/{done}")
sys.exit(bool(bad))
