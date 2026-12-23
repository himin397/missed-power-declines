"""63・64 の試験。人工の発電所（21 基・決まった変化を入れる）で、答えの分かる計算を確かめる。
使い方：.venv/bin/python -I 実験/test_63_まとめて見る.py
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A, B = load("m63", "63_まとめて見る.py"), load("m64", "64_まとめて見る_集計.py")
H = A.H
N = [0, 0]


def check(name, ok):
    N[0] += bool(ok)
    N[1] += 1
    print("○" if ok else "×", name)


def day(ix, n):
    return str((H.T0 + int(ix[n]) * np.timedelta64(10, "m")).astype("datetime64[D]"))


# --- 期間と組
E, b = A.spans("A", 2024)
check("A の比べる期間は 2024-04-01〜08-31", (day(E, 0), day(E, -1)) == ("2024-04-01", "2024-08-31"))
check("A の決める期間は 2023-06-01〜2024-02-29（うるう日を含み、3 月を含まない）", (day(b, 0), day(b, -1)) == ("2023-06-01", "2024-02-29"))
E, b = A.spans("B", 2025)
check("B の決める期間は 2024-04-01〜08-31", (day(E, 0), day(b, 0), day(b, -1)) == ("2025-04-01", "2024-04-01", "2024-08-31"))
check("変えた日は、A のどちらの期間にも入らない", all(not (H.slot(np.datetime64(A.DAY[0])) in set(x)) for x in A.spans("A", 2024)))
check("翼の改修の期間は、A・B の期間と重ならない", all(H.slot(np.datetime64(z, "D") + 1) <= min(x.min() for c, y in (("A", 2024), ("B", 2025)) for x in A.spans(c, y)) for _, z in A.M59.off_periods().values()))
check("変化の無い年の期間は、T13 の改修（2021-09-23）より前", max(x.max() for c in "AB" for y in A.NULL_YEARS for x in A.spans(c, y)) < H.slot(np.datetime64("2021-09-23")))
check("揺れの計算は 2021 年までの配列しか読まない", max(A.YEARS["揺れ"]) == 2021 == max(A.NULL_YEARS) and max(A.YEARS["実際"]) == 2025)
s = A.splits(30)
check("くじの組は 30 個・9 基ずつ・全部違い・実際の組と違う", len(set(s.values())) == 30 and all(len(set(v)) == 9 for v in s.values()) and A.TUNED not in s.values())
check("くじは番号だけで決まる（数を変えても同じ）", A.splits(200, 1)[7] == s[7] and A.splits(5, 1001) != A.splits(5, 1))
J = A.jobs("A", 2024, {0: A.TUNED, **A.splits(3)})
check("1 組で 21 回・直した 9 と そのまま 12", len(J) == 4 * 21 and sum(j[3] == "直した" for j in J) == 36)
sets = {0: A.TUNED, **A.splits(3)}
check("相手に、直した風車と自分が入らない", all(not set(j[5]) & set(sets[j[2]]) and j[4] not in j[5] for j in J))
check("相手の数は 12 と 11", {(j[3], len(j[5])) for j in J} == {("直した", 12), ("そのまま", 11)})


# --- 人工の発電所で、入れた変化が戻るか
def farm(k, at="2024-03-14", back=None, seed=1, sd=0.0):
    """風の元になる 1 本の系列から 21 基の出力を作る。9 基に at から k の変化。back から残り 12 基にも同じ変化"""
    rng = np.random.default_rng(seed)
    n = H.slot(np.datetime64("2025-10-01", "D"))
    t = np.arange(n)
    wind = 900 + 500 * np.sin(2 * np.pi * t / 144 / 3.7) + 300 * np.sin(2 * np.pi * t / 144 / 365.25) + 60 * rng.standard_normal(n)
    p = np.clip(wind, 50, 1850)[:, None] * rng.uniform(0.9, 1.1, 21) * (1 + 0.02 * rng.standard_normal((n, 21)))
    p[H.slot(np.datetime64(at)):, list(A.TUNED)] *= 1 + k
    if back:
        p[H.slot(np.datetime64(back)):, list(A.PLAIN)] *= 1 + k
    return {"power": p.astype(np.float32), "ok": np.ones((n, 21), bool), "yaw": np.full((n, 21), 200.0, np.float32)}


def calc(D, con, y, sets):
    A.G["D"], A.G["dir"] = D, np.full(len(D["ok"]), 200.0)
    return pd.DataFrame([A.one(j) for j in A.jobs(con, y, sets)])


D = farm(0.011, back="2025-01-01")
one = {0: A.TUNED}
a24, b25, a21 = calc(D, "A", 2024, one), calc(D, "B", 2025, one), calc(D, "A", 2021, one)
for w in B.WAYS:
    v = [B.table(x, w)["D"].iloc[0] for x in (a24, b25, a21)]
    check(f"{w}：2024 年 +1.1%・2025 年 −1.1%・2021 年 0（{v[0] * 100:.2f}・{v[1] * 100:.2f}・{v[2] * 100:.2f}）", abs(v[0] - .011) < .003 and abs(v[1] + .011) < .003 and abs(v[2]) < .002)
D2 = farm(0.0)
D2["power"][H.slot(np.datetime64("2024-03-14")):] *= 0.97
g = calc(D2, "A", 2024, one)
check(f"全基が同じだけ下がると、差を取る作り方では見えない（{B.table(g, '平均−そのまま')['D'].iloc[0] * 100:.2f}）", abs(B.table(g, "平均−そのまま")["D"].iloc[0]) < .004)

# --- T21 の外し方
ok = H.mask_works(np.ones((H.slot(np.datetime64("2025-01-01", "D")), 21), bool), A.LATE)
i = H.T.index("T21")
check("T21 は 05-02 まで外れ、05-03 から使う・ほかの風車は外れない", not ok[H.slot(np.datetime64("2024-05-02", "D")), i] and ok[H.slot(np.datetime64("2024-05-03", "D")), i] and ok[:, :i].all())

# --- 感度の確かめ：変化の無い年でも、T21 を本番と同じ所で外す
D3 = farm(0.0)
A.G["D"], A.G["T21"] = D3, {None: None}
m19 = A.data("A", 2019)["ok"]
d0, d1 = H.slot(np.datetime64("2019-03-14", "D")), H.slot(np.datetime64("2019-05-03", "D"))
check("揺れ_T21：A の 2019 年は T21 の 2019-03-14〜05-02 だけが外れる", not m19[d0:d1, i].any() and m19[:d0, i].all() and m19[d1:, i].all() and m19[:, :i].all())
check("揺れ_T21：B の 2020 年は、決める期間のある 2019 年の同じ所が外れる", (A.data("B", 2020)["ok"] == m19).all() and not (A.data("B", 2019)["ok"] == m19).all())
check("元の配列は書き換えない", D3["ok"].all())
e21 = [A.one(j) for j in (("A", 2019, 0, "直した", i, A.PLAIN), ("B", 2020, 0, "直した", i, A.PLAIN))]
A.G["T21"] = None
e0 = [A.one(j) for j in (("A", 2019, 0, "直した", i, A.PLAIN), ("B", 2020, 0, "直した", i, A.PLAIN))]
check(f"T21 の比べる行（A）と決める行（B）が、4 月〜5 月 2 日の 32 日ぶん減る（{e0[0]['n_e'] - e21[0]['n_e']}・{e0[1]['n_b'] - e21[1]['n_b']}）", e0[0]["n_e"] - e21[0]["n_e"] == 32 * 144 == e0[1]["n_b"] - e21[1]["n_b"] and e0[1]["n_e"] == e21[1]["n_e"])

# --- まとめ方
s = pd.DataFrame({"turbine": [f"T{k:02d}" for k in range(1, 10)], "e": [.01, .02, .03, .04, .05, .06, .07, .08, .90], "n_e": [1000] * 8 + [10]})
check("平均・中央値・行の重み", np.isclose(B.center(s, "平均"), s["e"].mean()) and np.isclose(B.center(s, "中央値"), .05) and abs(B.center(s, "行の重み") - .046) < .002)
s2 = s.assign(e=[np.nan] + list(s["e"][1:]))
check("1 基でも値が無ければ、組の値は作らない", np.isnan(B.value(s2.assign(n_e=1), pd.DataFrame({"e": [0.0] * 12, "n_e": 1}), "中央値−そのまま")).all())
check("まとめる式だけなら、値の無い風車は入れない・全部無ければ nan", np.isclose(B.center(s2, "中央値"), .055) and np.isnan(B.center(s.assign(e=np.nan), "平均")))
c = pd.DataFrame({"e": np.linspace(-.01, .02, 12), "n_e": 500})
for w in B.WAYS:
    k = .02
    d0, a0 = B.value(s, c, w)
    d1, _ = B.value(s.assign(e=(1 + s["e"]) * (1 + k) - 1), c, w)
    check(f"{w}：変化 k で D が k×(1＋直した側) 動く式が、入れ直した計算と同じ", np.isclose(d1, d0 + k * (1 + a0)))


# --- 閾値はその年を抜いて作る
def fake(shift, sd=.005, seed=3, years=A.NULL_YEARS, cons="AB", n=31):
    rng = np.random.default_rng(seed)
    out = []
    for con in cons:
        for y in years:
            for k in range(n):
                e = rng.normal(0, sd, 21)
                e[:9] += shift.get((con, y), 0)
                out += [{"con": con, "year": y, "split": k, "role": "直した" if j < 9 else "そのまま", "turbine": f"T{j + 1:02d}", "e": v, "n_e": 1000} for j, v in enumerate(e)]
    return pd.DataFrame(out)


T = B.table(fake({("A", 2019): .05}), "平均", B.SIZES)
z = {(r["比べ方"], r["基の数"]): r for r in B.null(T)}
y19 = next(r for r in z[("A", 9)]["年ごと"] if r["year"] == 2019)
check("1 年だけ大きくずれると、その年は全部が誤報になる（その年を抜いた閾値）", y19["高い側"] == y19["n"] == 31)
T = B.table(fake({}), "平均", B.SIZES)
z = {(r["比べ方"], r["基の数"]): r for r in B.null(T)}
check("独立な揺れ・平均・そのままを引かない時だけ、9 基の揺れは 1 基の 1/3 くらい", .25 < z[("A", 9)]["揺れSD%"] / z[("A", 1)]["揺れSD%"] < .42)
iid = fake({}, n=60)
for w in ("平均−そのまま", "中央値−そのまま"):
    q = {(r["比べ方"], r["基の数"]): r["独立とした時のSD%"] for r in B.apart(iid, w)}
    n_ = {(r["比べ方"], r["基の数"]): r["揺れSD%"] for r in B.null(B.table(iid, w, B.SIZES))}
    check(f"{w}：独立な人工データでは、参考の SD と実際の SD が、どの基の数でも 12% 以内で合う", all(abs(q[k] / n_[k] - 1) < .12 for k in q))
    if w == "平均−そのまま":
        f = {g: .5 * np.sqrt(1 / g + 1 / 12) for g in B.SIZES}
        check("平均の差なら、参考の SD は σ√(1/G＋1/12) と合う（1/√G ではない）", all(abs(q[("A", g)] / f[g] - 1) < .04 for g in B.SIZES) and q[("A", 9)] > 1.25 * q[("A", 1)] / 3)
try:
    B.apart(iid, "行の重み")
    check("行の重みの参考は作らずに止まる", False)
except KeyError:
    check("行の重みの参考は作らずに止まる", True)
check("独立な揺れなら、誤報は 5% の近く（2〜10%）", all(2 <= z[("A", 9)][k] <= 10 for k in ("誤報_高い側%", "誤報_低い側%")))
g9 = T[(T["con"] == "B") & (T["G"] == 9)]
hit = {k: 0 for k in B.KS}
for y in A.NULL_YEARS:
    up, h = g9[g9["year"] != y]["D"].quantile(.95), g9[g9["year"] == y]
    for k in B.KS:
        hit[k] += int((h["D"] + k * (1 + h["a"]) > up).sum())
check("検知の数が、別に数えたものと同じ", all(np.isclose(z[("B", 9)]["検知%"][f"{k * 100:g}"], hit[k] / len(g9) * 100) for k in B.KS))
check("8 割が警報になる大きさを入れると、ちょうど 8 割ほどが閾値を超える", abs(np.mean([v for y in A.NULL_YEARS for v in (g9[g9["year"] == y]["D"] + z[("B", 9)]["8割が警報になる大きさ%"] / 100 * (1 + g9[g9["year"] == y]["a"]) > g9[g9["year"] != y]["D"].quantile(.95))]) - .8) < .02)
n_small = T[(T["G"] == 1) & (T["con"] == "A")].groupby(["year", "split"]).size().unique().tolist() + T[(T["G"] == 4) & (T["con"] == "A")].groupby(["year", "split"]).size().unique().tolist()
check("下がる向きの検知も、別に数えたものと同じ", np.isclose(z[("B", 9)]["検知_下がる向き%"]["1"], sum(int((h["D"] - .01 * (1 + h["a"]) < g9[g9["year"] != y]["D"].quantile(.05)).sum()) for y in A.NULL_YEARS for h in [g9[g9["year"] == y]]) / len(g9) * 100))
check("8 割が警報になる大きさは、入れ直した時の警報の割合が 8 割以上（どの基の数でも）", all(80 <= r["その大きさでの警報の割合%"] < 82 for r in z.values()))
check("同じ値ばかりでも、その大きさで警報が 8 割以上になる（Codex の反例）", (np.array([0.0] * 10) < B.size80([0.0] * 10)).mean() == 1)
r9 = z[("B", 9)]
check("選ぶのに使った年と残りの年を足すと全体になる", r9["選ぶのに使った年"]["件"] == 62 and r9["残りの年"]["件"] == 93 and np.isclose((r9["選ぶのに使った年"]["高い側"] + r9["残りの年"]["高い側"]) / 155 * 100, r9["誤報_高い側%"]))
check("小さい組は、1 基なら 9 通り・4 基なら 20 通りまで", n_small == [9, 20])

# --- 実際の集計。くじの組は、同じ人工の発電所を組み替えて作る（変えた風車の効果は消さない）
nul = fake({})
rng = np.random.default_rng(5)
base = {("A", 2024): rng.normal(0, .005, 21), ("B", 2025): rng.normal(0, .005, 21)}
base[("A", 2024)][list(A.TUNED)] += .02
base[("B", 2025)][list(A.PLAIN)] += .02


def farm_rows(con, y, sets):
    out = []
    for k, st in sets.items():
        for j in range(21):
            out.append({"con": con, "year": y, "split": k, "role": "直した" if j in st else "そのまま", "turbine": H.T[j], "e": base[(con, y)][j], "n_e": 1000, "n_b": 2000, "share": .9})
    return pd.DataFrame(out)


r = pd.concat([farm_rows("A", 2024, {0: A.TUNED, **A.splits(200, 1001)}), farm_rows("B", 2025, {0: A.TUNED})], ignore_index=True)
tn = B.table(nul, "平均−そのまま")
S = B.real(r, tn, "平均−そのまま", tn)
check(f"実際：A は高い側・B は低い側（{S['A_2024']['推定%']}・{S['B_2025']['推定%']}）", S["A_2024"]["閾値の外"] == "高い側" and S["B_2025"]["閾値の外"] == "低い側")
check("参考区間が、入れた値を含む", S["A_2024"]["主"]["参考区間90%"][0] <= 2.0 <= S["A_2024"]["主"]["参考区間90%"][1])
q = S["A_2024"]["同じ年の中の、くじの組"]
check("くじの組は 200・実際の組が一番上・『p 値ではない』と書いてある", q["組"] == 200 and q["実際の組以上"] == 0 and "p 値）ではない" in q["読み方"])
t = B.table(r[(r["con"] == "A")], "平均−そのまま")
mix = t[t["split"] > 0].assign(m=lambda v: [len(set(A.splits(200, 1001)[k]) & set(A.TUNED)) for k in v["split"]])
check("変えた風車を多く含むくじほど値が大きい（効果を消していない組替え）", mix.groupby("m")["D"].mean().corr(pd.Series(sorted(mix["m"].unique()), index=sorted(mix["m"].unique()), dtype=float)) > .9)
check("1 基ずつの行の数と、使った行の割合を出す", S["A_2024"]["1 基ずつ"]["T21"] == {"e%": round(base[("A", 2024)][20] * 100, 2), "行_比べる": 1000, "行_決める": 2000, "使った行の発電量の割合": .9})

# 値の無い風車（Codex の反例）
for name, who in (("変えた 9 基の全部", A.TUNED), ("変えた 9 基のうち 8 基", A.TUNED[:8]), ("そのままの 1 基", A.PLAIN[:1])):
    x = r.copy()
    x.loc[(x["split"] == 0) & (x["con"] == "A") & x["turbine"].isin([H.T[j] for j in who]), "e"] = np.nan
    S2 = B.real(x, tn, "平均−そのまま", tn)
    check(f"{name}の値が無いと、『判定不能』になり、順位も和も出さない", S2["A_2024"]["閾値の外"] == "判定不能" and S2["A_2024"]["推定%"] is None and S2["A_2024"]["同じ年の中の、くじの組"]["実際の組以上"] == "判定不能" and S2["和"]["主"]["閾値の外"] == "判定不能" and S2["和"]["推定%"] is None and S2["B_2025"]["閾値の外"] == "低い側")
x = r.copy()
x.loc[(x["split"] == 1001) & (x["turbine"] == "T05"), "e"] = np.nan
q = B.real(x, tn, "平均−そのまま", tn)["A_2024"]["同じ年の中の、くじの組"]
check("値の無いくじの組は、順位の分母から外して数を書く", (q["組"], q["値が無くて外した組"]) == (199, 1))
x = nul.copy()
x.loc[(x["con"] == "A") & (x["year"] == 2018) & (x["split"] < 3) & (x["turbine"] == "T15"), "e"] = np.nan
z2 = next(v for v in B.null(B.table(x, "平均", B.SIZES)) if (v["比べ方"], v["基の数"]) == ("A", 9))
check("変化の無い年で値の無い組は、誤報の分母に入れず、外した数を書く", (z2["件"], z2["値が無くて外した組"]) == (152, 3) and next(v["n"] for v in z2["年ごと"] if v["year"] == 2018) == 28)
base9 = B.table(nul, "平均")
for name, keep, left, gone in (("1 年だけ残る", (2017,), 0, {2017: 31}), ("2 年だけ残る", (2017, 2018), 0, {2017: 31, 2018: 31}), ("3 年残る", (2017, 2018, 2019), 93, {}), ("1 年も残らない", (), 0, {})):
    v = next(v for v in B.null(base9.assign(D=base9["D"].where(base9["year"].isin(keep) | (base9["con"] == "B")))) if v["比べ方"] == "A")
    check(f"変化の無い年が{name}：判定できない組を 0% にせず分ける（Codex 2 回目の反例）", (v["件"], v["閾値が作れず判定不能の組（年ごと）"]) == (left, gone)
          and all((v[k] is None) == (left == 0) for k in ("誤報_高い側%", "誤報_低い側%", "8割が警報になる大きさ%")) and (v["検知%"]["1"] is None) == (left == 0))
check("閾値が作れない時は判定不能", B.real(r, tn.assign(D=np.nan), "平均−そのまま")["A_2024"]["閾値の外"] == "判定不能")
S3 = B.real(r, tn, "平均−そのまま", tn.assign(D=tn["D"] * 10))
check("主と感度で側が違えば『割れた』と書く", S3["A_2024"]["閾値の外"] == "主と感度で割れた")
tiny = r.assign(e=0.0)
tiny.loc[tiny["role"] == "直した", "e"] = .000049
check("和は、丸める前の値から計算する（0.0049% ＋ 0.0049% → 0.01%）", B.real(tiny, tn, "平均−そのまま")["和"]["推定%"] == .01)

q = B.pairs(B.table(nul, "平均"))
check("和と差の半分：A の年と次の年の B を組にする（4 年 × 31 組）", len(q) == 4 * 31 and sorted(q["year"].unique()) == [2017, 2018, 2019, 2020])
t = B.table(nul, "平均")
w = q.iloc[0]
get = lambda con, y: t[(t["con"] == con) & (t["year"] == y) & (t["split"] == w["split"])]["D"].iloc[0]
check("組にした値が、元の表と同じ", np.isclose(w["A"], get("A", w["year"])) and np.isclose(w["B"], get("B", w["year"] + 1)) and np.isclose(w["和"], w["A"] + w["B"]))
try:
    B.table(nul[nul["turbine"] != "T21"], "平均")
    check("組の数が足りない表は止まる", False)
except RuntimeError:
    check("組の数が足りない表は止まる", True)
ch = B.choose(pd.concat([fake({}, years=(2017, 2018), cons="A"), fake({("A", 2019): 9.0}, years=(2019,), cons="A")]))
check("選ぶ時は 2017・2018 年だけを使う（2019 年の大きな値が効かない）", ch["0 からのずれ（二乗平均の平方根%）"].max() < 1)

print(f"{N[0]}/{N[1]} 通過")
raise SystemExit(N[0] != N[1])
