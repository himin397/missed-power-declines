"""実験/228 の試験（作り物のデータ）。使い方：.venv/bin/python -I 実験/test_228_向きをずらす試験.py [本体の場所（変異試験用）]"""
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
PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "228_向きをずらす試験.py")
s = importlib.util.spec_from_file_location("m228", PATH)
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
bad, done = [], 0


def ck(name, ok):
    global done
    done += 1
    if not ok:
        bad.append(name)
        print("×", name)


def world(folder, days=60, cut=0.0, gain=0.0, seed=0, shake=None):
    """作り物：風向きは 170〜250 度をゆっくり動く。SMV6 は命令の時に cut だけ下がり、SMV5 は gain だけ上がる"""
    g = np.random.default_rng(seed)
    t = pd.date_range(M.START, periods=days * 1440, freq="min")
    n = len(t)
    k = np.arange(n)
    d = 210 + 35 * np.sin(2 * np.pi * k / 4000) + g.normal(0, 1, n)
    v = np.clip(8 + 2.5 * np.sin(2 * np.pi * k / 2900) + np.repeat(g.normal(0, .8, n // 30 + 1), 30)[:n], 3, 12)
    h = k // 60
    on = h % 2 == 1
    base = np.where((d >= 207) & (d < 230), np.where(d < 216, 20.0, 20 - (d - 216) * 1.2), 0) * np.where(v < 10, 1, .5)
    log = pd.DataFrame({"time": t, "control_log_offset_avg": np.where(on, base, 0), "control_log_offset_active_avg": (on & (v > 3.5)).astype(float), "control_log_wind_direction_filt_60s_deg_avg": d, "control_log_wind_speed_filt_60s_avg": v})
    c = {"time": t}
    for i in M.T:
        p = 1.0 * v ** 3 * (1 + .02 * i) * (1 + g.normal(0, .05, n))
        if i == 5:
            p = p * np.where((d >= 190) & (d < 220), .5, 1) * np.where(on & (base >= 5) & (d < 220), 1 + gain, 1)
        if i == 6:
            p = p * np.where(on & (base >= 5), 1 - cut, 1)
        c |= {f"active_power_{i}_avg": np.minimum(p, 2050), f"wind_speed_{i}_avg": v, f"wind_direction_{i}_avg": d % 360, f"derate_{i}": 0}
    c["nacelle_position_6_avg"] = (d + np.where(on, .8 * base, 0)) % 360
    q = pd.DataFrame(c)
    if shake:
        shake(q, h, k % 60)
    q.to_csv(os.path.join(folder, M.SCADA), index=False)
    log.to_csv(os.path.join(folder, M.LOG), index=False)
    return q


def tmp():
    return tempfile.mkdtemp(prefix="t228_")


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def stops(f, *a):
    try:
        quiet(f, *a)
    except SystemExit as e:
        return str(e)
    except FileExistsError:
        return "ある"
    return ""


# ---------- 封 ----------
A, B = tmp(), tmp()
world(A, 30)
world(B, 30, shake=lambda q, h, m: q.loc.__setitem__(((h % 2 == 1) | (m < 10), [c for c in q if c.startswith(("active", "wind_speed", "nacelle"))]), 777.0))
ja, jb = os.path.join(A, "a.json"), os.path.join(B, "b.json")
quiet(M.scout, A, ja), quiet(M.scout, B, jb)
ck("下見は、入の時間と毎時 0〜9 分の値を変えても変わらない", open(ja).read() == open(jb).read())
X = M.tens(A, True)
hh = M.hour(X["time"].to_series())
ck("封：入の時間の値が残っていない", np.isnan(X["power"][hh % 2 == 1]).all() and np.isfinite(X["power"][hh % 2 == 0]).any())
ck("封：毎時 0〜9 分の値も残っていない", np.isnan(X["power"][X["time"].minute < 10]).all() and np.isnan(X["face"][X["time"].minute < 10]).all())
Y = M.tens(A, False)
ck("封なし：入の時間の値がある", np.isfinite(Y["power"][hh % 2 == 1]).any())
ck("計算は、指紋が無ければ止まる", "指紋" in stops(M.compute, A, os.path.join(A, "無い"), os.path.join(A, "o.csv")))
ck("計算は、出力があれば止まる", "既にある" in stops(M.compute, A, ja, ja))

keep = M.expect


def leak(X, d, i):
    u, y, f, g = keep(X, d, i)
    return u, y, f + np.nan_to_num(X["power"][odd_, 5]).mean() * 1e-6, g


odd_ = hh % 2 == 1
mk = os.path.join(A, "指紋")
open(mk, "w").write("x")
M.expect = leak
ck("計算は、入の値が切の行に漏れたら止まる", "漏れ" in stops(M.compute, A, mk, os.path.join(A, "o.csv")) and not os.path.exists(os.path.join(A, "o.csv")))
M.expect = keep

# ---------- 10 分値 ----------
C = tmp()


def holes(q, h, m):
    q.loc[30:32, "active_power_1_avg"] = np.nan          # 30〜39 分の 3 分が空 → 使わない
    q.loc[40:41, "active_power_1_avg"] = np.nan          # 2 分が空 → 使う
    q.loc[50, "derate_2"] = 1                            # 1 分でも抑制の印 → SMV2 だけ使わない
    q.loc[20:29, "active_power_3_avg"] = -5.0            # 出力が 0 以下 → 使わない
    q.loc[20:24, "wind_direction_7_avg"], q.loc[25:29, "wind_direction_7_avg"] = 350.0, 10.0


w = world(C, 3, shake=holes)
Z = M.tens(C, False)
ck("10 分値：8 分に満たなければ空", np.isnan(Z["power"][3, 0]) and not Z["ok"][3, 0])
ck("10 分値：8 分あれば平均", abs(Z["power"][4, 0] - w["active_power_1_avg"][42:50].mean()) < 1e-6)
ck("10 分値：抑制の印は、その風車だけ外す", not Z["ok"][5, 1] and Z["ok"][5, 0])
ck("10 分値：出力 0 以下は外す", not Z["ok"][2, 2])
ck("10 分値：風向きは円の平均", abs((Z["dir"][2, 6] + 180) % 360 - 180) < 1e-6)
w2 = pd.concat([w.iloc[:6], w.iloc[5:]])
D2 = tmp()
w2.to_csv(os.path.join(D2, M.SCADA), index=False)
ck("時刻の重なりで止まる", "重なり" in stops(M.tens, D2, False))

# ---------- 命令の表・風向き ----------
tb = M.table(A)
ck("命令の表：真ん中は 20 度・外は 0 度", tb[210, 7] == 20 and tb[180, 7] == 0 and tb[240, 7] == 0)
ck("命令の表：速い風では半分", abs(tb[210, 10] - 10) < 1e-9)
ck("命令：風向きか風速が無ければ 0", (M.command(tb, np.array([np.nan, 210.5]), np.array([7.0, np.nan])) == 0).all())
ck("命令：表のとおり", M.command(tb, np.array([210.5, 359.99, 180.0]), np.array([7.5, 7.0, 7.0])).tolist() == [20.0, 0.0, 0.0])
F = {"ok": np.ones((3, 7), bool), "dir": np.tile([350.0, 10, 350, 200, 200, 90, 10], (3, 1)), "wind": np.tile([1.0, 2, 3, 99, 99, 99, 4], (3, 1))}
F["ok"][1, 0] = False
F["ok"][2, :2] = False
d, v = M.farm(F)
ck("相手の風向き：4 基の円の平均（SMV4〜6 は見ない）", min(d[0], 360 - d[0]) < 1e-6 and v[0] == 2.5)
ck("相手の風向き：3 基あれば出し、2 基なら出さない", np.isfinite(d[1]) and np.isnan(d[2]) and np.isnan(v[2]))

K = {k: v.copy() for k, v in F.items()}
K["ok"][:] = True
K["dir"][0, [0, 1]] = np.nan
K["dir"][1, 0], K["ok"][1, 0] = 100.0, False
d, v = M.farm(K)
ck("相手の風向き：風向きのある風車が 2 基なら、風速が 4 基あっても出さない", np.isnan(d[0]))
ck("相手の風向き：使えない風車の向きは入れない", abs((d[1] - M.circ(np.array([10.0, 350, 10])) + 180) % 360 - 180) < 1e-5)
ck("命令：風速で変わる", M.command(tb, np.array([210.5, 210.5]), np.array([7.5, 10.5])).tolist() == [20.0, 10.0])

# ---------- 見込み ----------
X = M.tens(A, False)
d, _ = M.farm(X)
u, y, f, good = M.expect(X, d, 6)
h = M.hour(X["time"].to_series())[u]
ck("見込み：毎時 0〜9 分の行は無い", (X["time"][u].minute >= 10).all())
X2 = {**X, "power": X["power"].copy()}
odd = M.hour(X["time"].to_series()) % 2 == 1
X2["power"][odd, 5] *= 3
f2 = M.expect(X2, d, 6)[2]
ck("見込み：入の時間の実際の値は、学ぶ側に入らない", np.array_equal(f, f2))
X3 = {**X, "power": X["power"].copy()}
first = (M.hour(X["time"].to_series()) // 24 // M.DAYS) % M.FOLDS == 0
X3["power"][first, 5] *= 3
f3 = M.expect(X3, d, 6)[2]
g = (h // 24 // M.DAYS) % M.FOLDS == 0
ck("見込み：自分のまとまりの行は、学ぶ側に入らない", np.array_equal(f[g], f3[g]) and not np.array_equal(f[~g], f3[~g]))
X4 = {**X, "power": X["power"].copy()}
X4["power"][:, 3:5] = 1.0
ck("見込み：SMV4・5 の出力は使わない", np.array_equal(f, M.expect(X4, d, 6)[2]))
r1 = M.expect(X, d, 1)
X5 = {**X, "power": X["power"].copy()}
X5["power"][odd, 0] *= 2
ck("見込み：相手を見込む時に、自分の出力を使わない", np.array_equal(r1[2], M.expect(X5, d, 1)[2]))
X6 = {**X, "power": X["power"].copy(), "ok": X["ok"].copy()}
some = np.arange(len(odd)) % 7 == 0
X6["power"][some, 5], X6["ok"][some, 5] = 1.0, False
u6, y6, f6, g6 = M.expect(X6, d, 6)
ck("見込み：使えない行は学ばないが、行は残す", np.array_equal(u6, u) and not g6[some[u6]].any() and g6[~some[u6]].all() and abs(y[g6].sum() / f6[g6].sum() - 1) < .02)
ck("見込み：だいたい当たる", abs(y.sum() / f.sum() - 1) < .02)

# ---------- 差と p ----------
q = pd.DataFrame({"時": [f"2020-03-{1 + k // 10:02d} 00:00" for k in range(200)], "時間": np.arange(200) // 2, "入": (np.arange(200) // 2) % 2, "見込み": 100.0})
q["実際"] = np.where(q["入"] == 1, 90.0, 100.0) + np.random.default_rng(1).normal(0, 3, 200)
t1 = M.test(q, -1)
on = q["入"] == 1
ck("D は、比の比 − 1", abs(t1["D %"] - 100 * (q["実際"][on].sum() / q["実際"][~on].sum() * (~on).sum() / on.sum() - 1)) < 1e-9)
ck("p：下がる側で小さく、上がる側で 1 に近い", t1["p"] < .001 and M.test(q, 1)["p"] > .99 and M.test(q, 0)["p"] < .001)
ck("組は 2 時間ごと", t1["2 時間の組"] == 50 and t1["日"] == 20 and t1["行（入・切）"] == [100, 100])
z = q.assign(実際=100 + np.random.default_rng(2).normal(0, 3, 200))
ck("何も無ければ、p は小さくない", .05 < M.test(z, 0)["p"])
lump = pd.DataFrame({"時": "2020-03-01", "時間": np.repeat([0, 1, 2, 3], 50), "入": np.repeat([0, 1, 0, 1], 50), "見込み": 1.0, "実際": np.repeat([1.0, .9, 1.0, .9], 50)})
ck("p：組が 2 つしか無ければ、行が多くても小さくならない", M.test(lump, -1)["p"] > .2)
ck("片方に行が無ければ空", M.test(q[q["入"] == 1], -1)["D %"] is None)
a, b = M.width(q)
ck("幅は D を挟む", a < t1["D %"] < b and b - a < 5)
L = pd.DataFrame({"見込み": [1.0, 3.0], "命令": [20.0, 0.0]})
ck("見込む損：見込みの重みつき", abs(M.loss(L, 2) - 25 * (np.cos(np.deg2rad(20)) ** 2 - 1)) < 1e-9)
ck("見込む損：8 割だけ動く", abs(M.loss(L, 1, .5) - 25 * (np.cos(np.deg2rad(10)) - 1)) < 1e-9)
ck("届く割合：0 で 5%・大きいほど上がる", M.reach(1.0)["0"] == .05 and M.reach(1.0)["3"] == .91)

# ---------- 通し ----------
def full(**k):
    A = tmp()
    world(A, **k)
    c, j, m = (os.path.join(A, n) for n in ("c.csv", "j.json", "指紋"))
    open(m, "w").write("x")
    quiet(M.compute, A, m, c)
    quiet(M.decide, c, j)
    return c, json.load(open(j, encoding="utf-8"))


c, R = full(cut=.05, gain=.10)
J = list(R["判定"].values())
S = R["側ごと"]
ck("通し：入れた変化を両方「はい」にする", J[0] is True and J[1] is True)
ck("通し：大きさが合う", abs(S["ずらす側"]["D %"] + 5) < 1.0 and abs(S["助けられる側"]["D %"] - 10) < 4)
ck("通し：相手と、命令の無い時は 0 に近い", abs(S["向きを変えない相手"]["D %"]) < .6 and all(abs(v["D %"]) < 1.2 for v in R["命令の無い時の入と切の差（風向き 195〜245 度の外・両側 p）"].values()))
ck("通し：向きは命令の半分以上動いた・釣り合いは 1 に近い", next(v for k, v in R["判定"].items() if k.startswith("_向き")) is True and abs(R["入と切の行の釣り合い"]["ずらす側"]["見込みの平均の比（入 ÷ 切）"] - 1) < .1)
ls = R["実際に動いた割合から見込む損 %（cos の 1・1.9・3 乗）"]
ck("通し：実際に動いた割合の損は、命令どおりより小さい", 0 > ls[1] > R["ずらした角度から見込む損 %（命令どおり・cos の 1・1.9・3 乗）"][1])
k = R["SMV6 の向きが実際に動いた大きさ（度。入・切・差・命令）"]["15 度以上"]
ck("通し：動いた大きさは命令の 8 割", abs(k[2] / k[3] - .8) < .08 and abs(k[1]) < .5)
q = pd.read_csv(c)
P = M.pick(q)
ck("助けられる側は 220 度より小さい時だけ・ずらす側は全部", P["助けられる側"]["風向き"].max() < 220 < P["ずらす側"]["風向き"].max())
ck("組の時は 5 度以上・見込み 100 kW 以上", all(v["命令"].min() >= 5 and v["見込み"].min() >= 100 for v in P.values()))
ck("側の風車", set(P["ずらす側"]["風車"]) == {6} and set(P["助けられる側"]["風車"]) == {5} and set(P["向きを変えない相手"]["風車"]) == {1, 2, 3, 7})
_, N = full(cut=0.0, gain=0.0, seed=3)
ck("通し：何も入れなければ、大きさは 0 に近い", abs(N["側ごと"]["ずらす側"]["D %"]) < 1.2)
_, V = full(cut=-.05, gain=-.10)
ck("通し：逆向きなら「いいえ」", list(V["判定"].values())[:2] == [False, False])


def judge(q):
    j = os.path.join(tmp(), "j.json")
    p = j + ".csv"
    q.to_csv(p, index=False)
    quiet(M.decide, p, j)
    return json.load(open(j, encoding="utf-8"))


few = judge(q[(q["風車"] != 6) | (q["命令"] < 5) | (q["時"] < "2020-02-29")])
ck("行か日が足りなければ、判定 1 は空・判定 2 は残る", list(few["判定"].values())[0] is None and list(few["判定"].values())[1] is True)
side = lambda t, on: q[(q["風車"] == t) & (q["命令"] >= 5) & (q["見込み"] >= 100) & (q["入"] == on) & ((t == 6) | (q["風向き"] < 220))].index
for t, need in ((6, 200), (5, 75)):
    for on in (1, 0):
        ix = np.random.default_rng(0).permutation(side(t, on))
        a, b = (list(judge(q.drop(ix[k:]))["判定"].values())[6 - t] for k in (need - 1, need))
        ck(f"判定 {7 - t}：{'入' if on else '切'}だけが {need} 行に 1 足りなければ空・ちょうどなら答える", a is None and b is not None)
ix = side(6, 1)
for k, want in ((14, True), (15, False)):
    z = q.copy()
    z.loc[ix, "時"] = [f"2020-01-{1 + j % k:02d} {j}" for j in range(len(ix))]       # 行の数はそのままで、日だけを減らす
    ck(f"判定 1：入の行は足りていて、日だけが {k} の時", (list(judge(z)["判定"].values())[0] is None) == want)
off = q.assign(使える=np.where((q["風車"] == 6) & (q["入"] == 1) & (q["命令"] >= 5) & (q.index % 5 == 0), 0, q["使える"]))
Ro = judge(off)
ck("使えない行は判定に入れず、落とした数に出し、補助では戻す", Ro["側ごと"]["ずらす側"]["行（入・切）"][0] < S["ずらす側"]["行（入・切）"][0] and Ro["抑制の印か出力 0 以下で落とした行［落とした・残した］"]["6"]["入"] == [S["ずらす側"]["行（入・切）"][0] - Ro["側ごと"]["ずらす側"]["行（入・切）"][0], Ro["側ごと"]["ずらす側"]["行（入・切）"][0]] and Ro["補助（先に決めた）"]["抑制の印や出力 0 以下でも落とさない"]["ずらす側"]["行（入・切）"] == S["ずらす側"]["行（入・切）"])
still = judge(q.assign(向き=q["風向き"]))
ck("向きが動いていなければ、その印が「いいえ」", next(v for k, v in still["判定"].items() if k.startswith("_向き")) is False)
tag = lambda R: next(v for k, v in R["判定"].items() if k.startswith("札"))
up = lambda m: q.assign(実際=np.where(m & (q["入"] == 1), q["実際"] * 1.1, q["実際"]))
ck("札 ①：相手の入だけを上げると付く", tag(judge(up(q["風車"].isin(M.REF) & (q["命令"] >= 5))))[0] and not tag(R)[0])
ck("札 ④：命令の無い時の SMV6", tag(judge(up((q["風車"] == 6) & (q["命令"] == 0))))[3:] == [True, tag(R)[4]])
edge = judge(up((q["風車"] == 6) & (q["命令"] == 0) & q["風向き"].between(195, 245)))
ck("札 ④：195〜245 度の中の差では付かず、記述に出る", tag(edge)[3] == tag(R)[3] and edge["命令の無い時の入と切の差（同・中。ずらしの漏れが混じりうる・記述）"]["6"]["D %"] > 8)
ck("札 ⑤：命令の無い時の SMV5", tag(judge(up((q["風車"] == 5) & (q["命令"] == 0))))[3:] == [tag(R)[3], True])
ck("重なった行で止まる", "重なり" in stops(judge, pd.concat([q, q.iloc[[3]]])))
ck("値の無い行で止まる", "値の無い" in stops(judge, q.assign(見込み=q["見込み"].where(q.index != 5))))
ck("補助：見込みを使わない・切らない・大きさ別が並ぶ", set(R["補助（先に決めた）"]) == {"見込みを使わない（実際の出力だけ）", "定格より下だけ（見込みが定格の 97% より低い）", "助けられる側を 220 度で切らない", "抑制の印や出力 0 以下でも落とさない", "命令 15 度以上", "命令 5〜15 度"})
n = {k: sum(v["ずらす側"]["行（入・切）"]) for k, v in R["補助（先に決めた）"].items() if "ずらす側" in v}
ck("補助：大きさ別を足すと全部", n["命令 15 度以上"] + n["命令 5〜15 度"] == sum(S["ずらす側"]["行（入・切）"]) and n["命令 15 度以上"] > 0 < n["命令 5〜15 度"])

print(f"{done - len(bad)}/{done}")
sys.exit(bool(bad))
