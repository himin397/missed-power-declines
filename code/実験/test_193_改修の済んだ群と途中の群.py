"""193 の試験（作り物のデータだけ）。使い方：.venv/bin/python -I 実験/test_193_改修の済んだ群と途中の群.py"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m193", os.path.join(HERE, "193_改修の済んだ群と途中の群.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
OK = [0, 0]


def check(name, ok):
    OK[0] += bool(ok)
    OK[1] += 1
    print("○" if ok else "×", name, flush=True)


def stops(f, *a):
    try:
        f(*a)
    except SystemExit as e:
        return "止める" in str(e)
    return False


close = lambda a, b, t=1e-9: np.allclose(np.array(a, float), np.array(b, float), atol=t, rtol=0)
T, names = Z.H.T, [*Z.A, *Z.B]
w = Z.works()
# --- 1. 群・期間・仕事の一覧
check("群：A 12 基・B 6 基・重ならない・T13・T06・T16 は入らない", len(Z.A) == 12 and len(Z.B) == 6 and not set(Z.A) & set(Z.B) and not {"T13", "T06", "T16"} & {*Z.A, *Z.B})
check("A は 2022-10-03 までに終わり、B は 2022-07-14 より後に始まって 2023-04〜05 に終わる（取り付け日の一覧と照らす）", all(w[T.index(t)][1] <= "2022-10-03" and w[T.index(t)][0] >= "2022-07-01" for t in Z.A) and all(w[T.index(t)][0] >= "2022-07-14" and "2023-04-01" <= w[T.index(t)][1] <= "2023-05-31" for t in Z.B))
ok = np.ones((Z.H.slot("2024-01-01"), 21), bool)
m, s = Z.masked(ok, w), Z.H.slot
check("作業の期間を外すのは A だけ（T09 の 2022-10-03 は外れ、10-04 は使える・B の T07 は 2022 年の冬も使える・T13 も外さない）", not m[s("2022-10-03"), T.index("T09")] and m[s("2022-10-04"), T.index("T09")] and m[:, T.index("T07")].all() and m[:, T.index("T13")].all() and ok.all())
check("期間：10 月から 5 か月・30 日・行の範囲", Z.months("2022-10", 5) == ("2022-10-01", "2023-03-01") and Z.days("2022-07-23", 30) == ("2022-07-23", "2022-08-22") and Z.cut(("2016-01-02", "2016-01-03")) == slice(144, 288))
check("作業がまだ始まっていない相手：窓の終わりの翌日に始まるものは入り、前の日に始まるものは入らない・自分と T13 は入らない", Z.unstarted(w, "T05", "2022-08-22") == ("T07", "T09", "T11", "T12", "T14", "T16", "T18") and "T18" not in Z.unstarted(w, "T05", "2022-08-23") and "T05" not in Z.unstarted(w, "T05", "2022-07-01") and "T13" not in Z.unstarted(w, "T05", "2021-09-01") and len(Z.unstarted(w, "T05", "2021-09-01")) == 19)
S, SN, SE = Z.splits("群", "本番"), Z.splits("群", "変化の無い年"), Z.splits("東なし", "本番")
check("分け方：200 通り・0 番は実際・どれも 12 基と 6 基で重ならない・全部違う・もう一度作っても同じ", len(S) == 200 and S[0] == (Z.A, Z.B) and all(len(a) == 12 and len(b) == 6 and {*a, *b} == set(names) for a, b in S) and len({a for a, _ in S} | {tuple(sorted(Z.A))}) == 200 and S == Z.splits("群", "本番") and SN == S[:100])
check("東なしの分け方：13 基を 8 基と 5 基・東の 5 基は入らない・0 番は実際", len(SE) == 200 and SE[0] == (Z.A[:8], Z.B[:5]) and all(len(a) == 8 and len(b) == 5 and not {*a, *b} & set(Z.EAST) for a, b in SE) and len({a for a, _ in SE}) == 200)
J, K = Z.jobs("本番", w), Z.jobs("変化の無い年", w)
g = [j for j in J if j[0] == "群"]
check("本番の仕事：200 通り × 18 基・相手はもう片方の群の全部・基準 2021-07 から 12 か月・窓は 2022 年と 2023 年の 10〜2 月", len(g) == 3600 and all(set(j[4]) == set(S[int(j[1])][1 if j[3] in S[int(j[1])][0] else 0]) for j in g) and all(j[5] == ("2021-07-01", "2022-07-01") and j[6] == [("2022-10", ("2022-10-01", "2023-03-01")), ("2023-10", ("2023-10-01", "2024-03-01"))] for j in g))
d, e = ([j for j in J if j[0] == k] for k in ("抜き", "東なし"))
check("抜き：18 基を 1 基ずつ、数える側からも相手からも外す・本番だけ", len(d) == 18 * 17 and all(j[1] not in (j[3], *j[4]) and {j[1], *j[4]} >= set(Z.B if j[3] in Z.A else Z.A) - {j[1]} and len(j[4]) >= 5 and not (set(j[4]) & set(Z.A if j[3] in Z.A else Z.B)) for j in d) and not [j for j in K if j[0] == "抜き"])
check("東なしの仕事：200 通り × 13 基・相手はもう片方の側の全部", len(e) == 2600 and all(set(j[4]) == set(SE[int(j[1])][1 if j[3] in SE[int(j[1])][0] else 0]) for j in e))
k13 = [j for j in K if j[0] == "T13"]
check("物差しの確かめ：T13 を、群 A と群 B から・変化の無い年と同じ基準と窓・本番には無い", [(j[1], j[2], j[3], j[4]) for j in k13] == [(k, y, "T13", s) for y in Z.NULL for k, s in (("A", Z.A), ("B", Z.B))] and all(j[5] == Z.months(j[2] + "-07", 12) and [v for v, _ in j[6]] == list(Z.NULL[j[2]]) for j in k13) and k13[-1][6] == [("2021-10", ("2021-10-01", "2022-03-01"))] and not [j for j in J if j[0] == "T13"])
old_ = pd.DataFrame([(j[0], j[1], j[2], v, j[3], " ".join(j[4]), 1, 2, .5) for j in K[:3] for v, _ in j[6]] + [("群", "0", "2016", "2017-10", "T99", "x", 1, 2, .5)], columns=["種類", "分け方", "組", "窓", "i", "相手", "基準の行", "窓の行", "m"])
ka, kb = Z.kept(K[:5], old_)
kc, kd = Z.kept(K[:5], old_.iloc[1:].assign(相手=lambda v: ["違う", *v["相手"].iloc[1:]]))
ke, kf = Z.kept(K[:3], old_.iloc[1:])                                     # 0 番の仕事の、窓 2 つのうち 1 つだけが欠けている
kg, kh = Z.kept(K[:3], old_.assign(相手=["違う", *old_["相手"].iloc[1:]]))
check("前の出力を使う：欠けた窓のある仕事と、相手の違う仕事は、残りの行も使わずに計算し直す", len(ke) == len(kg) == 4 and kf == kh == K[:1])
check("前の出力を使う：同じ仕事の行だけ残し、足りない仕事だけ計算する・窓が 1 つでも欠けるか相手が違えば計算し直す", len(ka) == 6 and kb == K[3:5] and len(kc) == 4 and kd == [K[0], *K[3:5]] and all(len(r) == 9 for r in ka))
e3, n3 = ([j for j in q if j[0] == "早い 3 基"] for q in (J, K))
check("参考：3 基・窓は作業の翌日から 30 日・相手は始まっていない風車の全部・基準は前の年の 7 月から", [j[3] for j in e3] == ["T05", "T02", "T01"] and all(j[6] == [("2022", Z.days(Z.EARLY[j[3]], 30))] and j[5] == ("2021-07-01", "2022-07-01") for j in e3) and e3[2][4] == ("T07", "T09", "T11", "T12"))
check("変化の無い年の仕事は、どれも 2022-02 までに終わる・群は 9 つの窓・参考は同じ相手と暦の日で 5 つの年", max(v[1] for j in K for _, v in j[6]) == "2022-03-01" and len({(j[2], v[0]) for j in K if j[0] == "群" for v in j[6]}) == len({(j[2], v[0]) for j in K if j[0] == "東なし" for v in j[6]}) == 9 and {j[6][0][0] for j in n3} == {"2017", "2018", "2019", "2020", "2021"} and {j[3:5] for j in n3} == {j[3:5] for j in e3} and all(int(j[5][0][:4]) == int(j[6][0][0]) - 1 and j[6][0][1][0][4:] == Z.EARLY[j[3]][4:] for j in n3) and len([j for j in K if j[0] == "群"]) == 5 * 1800 and len([j for j in K if j[0] == "東なし"]) == 5 * 1300)

# --- 2. 1 基の上がり
G = np.random.default_rng(0)
N = 12000
wind = G.uniform(3.5, 11.5, N)
base = 2300 * np.clip((wind - 3) / 9, .02, 1) ** 2
P = np.column_stack([base * f * (1 + G.normal(0, .03, N)) for f in (1, .9, .95, 1.02, .8)]).astype(np.float32)
P[8000:10000, 0] *= 1.05
O, D = np.ones((N, 5), bool), np.full(N, 200.0)
O[100:200, 1:3] = False                                                   # 相手 4 基のうち 2 基が使えない（半分は足りる）
O[200:260, 1:4] = False                                                   # 3 基が使えない（足りない）
O[400:440, 0] = False
D[300:350] = np.nan
P[~O] = 9999                                                              # 使えない所の値が、見込みに入らないこと
n, v = Z.rise(P, O, D, 0, [1, 2, 3, 4], slice(0, 8000), [slice(8000, 10000), slice(10000, 12000), slice(0, 350)])
check("入れた 5% の上がりが戻る・入れない窓は 0 に近い・行の数（自分か風向きの無い行と、相手が半分に満たない行を落とす）・行が足りない窓は値なし", abs(v[0][1] - .05) < .01 and abs(v[1][1]) < .01 and n == 8000 - 60 - 40 - 50 and [x[0] for x in v] == [2000, 2000, 240] and np.isnan(v[2][1]))
check("相手の側の 1 基だけが上がると、少しだけ下がりに見える・基準の行が足りなければ値なし", -.05 < Z.rise(P, O, D, 1, [0, 2, 3, 4], slice(0, 8000), [slice(8000, 10000)])[1][0][1] < -.002 and np.isnan(Z.rise(P, O, D, 0, [1, 2, 3, 4], slice(0, 600), [slice(8000, 10000)])[1][0][1]) is np.False_ and np.isnan(Z.rise(P, O, D, 0, [1, 2, 3, 4], slice(0, 500), [slice(8000, 10000)])[1][0][1]))


# --- 3. 群の差・p・見分けられる割合
def table(up, seed=1, noise=0.0, common=.01):
    """分け方 × 風車の m：相手の側に比べた上がり（up_i − 相手の平均）＋ 共通のずれ ＋ 風車ごとの動き"""
    r = np.random.default_rng(seed)
    x = {t: up.get(t, 0) + (r.normal(0, noise) if noise else 0) for t in names}
    return np.array([[x[t] - np.mean([x[j] for j in (b if t in a else a)]) + common for t in names] for a, b in S])


up = {t: .03 for t in Z.A}
c = Z.cell(table(up), S)
check("群の差：共通のずれは消える・A が 3% 上がれば D は 3%・実際の分け方がいちばん大きいので p は 1/200", close(c["D %"], 3) and close(c["片側 p"], 1 / 200))
check("片側 p：実際の分け方も数える・同じ値は「以上」に入れる・下の側は数えない", Z.part(np.array([1.0, 1.0, 0.0, -1.0])) == .5 and Z.part(np.array([0.0, 1.0, 2.0])) == 1 and Z.part(np.array([2.0, 1.0, 0.0, 0.0])) == .25)
M = table({}, 3, .01)
Dn = np.array([(np.mean([M[n, names.index(t)] for t in a]) - np.mean([M[n, names.index(t)] for t in b])) / 2 for n, (a, b) in enumerate(S)])
check("群の差と 95% 点：平均を 1 つずつ取った値と同じ", close([Z.cell(M, S)[k] for k in ("D %", "片側 p", "入れ替えた時の 95% 点 %")], [100 * Dn[0], (Dn >= Dn[0] - 1e-12).mean(), 100 * np.quantile(Dn, .95)]))


def slow(M, d, S):
    """定義どおりに：本当の A を 1 つ決めて、その風車が d だけ上がった表を作り直し、p を数える"""
    hit, U = [], [*S[0][0], *S[0][1]]
    for n0, (a0, _) in enumerate(S):
        X = M + np.array([[d * ((t in a0) - np.mean([j in a0 for j in (b if t in a else a)])) for t in U] for a, b in S])
        u = np.array([(np.mean([X[n, U.index(t)] for t in a]) - np.mean([X[n, U.index(t)] for t in b])) / 2 for n, (a, b) in enumerate(S)])
        hit.append((u >= u[n0] - 1e-12).mean() <= .05)
    return np.mean(hit)


q = Z.power(M, S)
check("見分けられる割合：上がりを足した表で入れ替えをやり直した割合と同じ・大きいほど増える・全部は届かない", close([q["1%"], q["2%"]], [slow(M, .01, S), slow(M, .02, S)]) and q["1%"] <= q["1.5%"] <= q["2%"] <= q["3%"] and q["1%"] < 1 and list(q) == ["1%", "1.5%", "2%", "3%"])
Sn = Z.splits("群", "変化の無い年")
Mn = {"2016-10": M[:100], "2017-10": table({}, 4, .004)[:100]}
Mn[Z.DIFF] = Mn["2016-10"] - Mn["2017-10"]
f1, f2 = Z.found(Mn["2016-10"], Sn), Z.found(Mn[Z.DIFF], Sn)
tw = Z.twice(Mn, Sn)
check("両方「はい」の割合：同じ本当の A で数える・どちらか 1 つの割合より大きくならない・power と found は同じ数え方", f1.shape == (4, 100) and close(list(Z.power(Mn["2016-10"], Sn).values()), f1.mean(1)) and close(list(tw.values()), [np.mean([a and b for a, b in zip(x, y)]) for x, y in zip(f1, f2)]) and tw["1%"] < min(f1[0].mean(), f2[0].mean()) + 1e-12 and list(tw) == ["1%", "1.5%", "2%", "3%"])
nl = {"2016": {"群": {"2017-10": {"D %": .2}, "2018-10": {"D %": 9}, Z.DIFF: {"D %": -.5}}}, "2019": {"群": {"2020-10": {"D %": .6}, "2021-10": {"D %": 8}, Z.DIFF: {"D %": .9}}}, "2020": {"群": {"2021-10": {"D %": .1}}}}
check("札 ③ の線：窓 1 と同じ離れ方の窓だけの最大と、差の最大", Z.widest(nl) == [.6, .9])
good, no = ([{"片側 p": p, "D %": d} for p, d in v] for v in (((.01, 2), (.5, 0), (.01, 2)), ((.01, 2), (.5, 0), (.2, 2))))
check("札：①1 基でも変われば付く ②東なしで、どちらかが「いいえ」なら付く ③どちらかの D が線を越えなければ付く（線ちょうどは付く）", Z.tags(good, [[], []], good, [.6, .9]) == [False] * 3 and Z.tags(good, [[], ["T01"]], good, [.6, .9]) == [True, False, False] and Z.tags(good, [["T01"], []], good, [.6, .9])[0] is True and Z.tags(good, [[], []], no, [.6, .9]) == [False, True, False] and Z.tags(good, [[], []], good, [2, .9]) == [False, False, True] and Z.tags(good, [[], []], good, [.6, 2.1]) == [False, False, True])
check("見えた：両方「はい」で、札が 1 つも無い時だけ", Z.visible([True, True, True], [False] * 3) is True and Z.visible([True, False, False], [False] * 3) is False and not any(Z.visible([True, True, True], t) for t in ([True, False, False], [False, True, False], [False, False, True])))
check("答え：窓 1 の p と、差の p で決める（0.05 ちょうどは「はい」・窓 2 の p は見ない）", (lambda f: f(.05, 1, .05) == [True] * 3 and f(.051, 0, .01) == [False, True, False] and f(.01, 0, .2) == [True, False, False])(lambda *p: Z.answers([{"片側 p": x} for x in p])))
check("境目の帯：0.03〜0.10・窓 1 と、差の p で見る", (lambda f: f(.03, .5, .10) == [True, True] and f(.029, .05, .101) == [False, False])(lambda *p: Z.edges([{"片側 p": x} for x in p])))


# --- 4. 最後まで
def rows(which, up_of, noise=.004, bad=()):
    """決めた仕事の一覧から、作り物の m の表。up_of(組, 窓)＝風車ごとの上がり"""
    out, memo = [], {}
    for kind, n, y, i, refs, _, wins in Z.jobs(which, w):
        for k, (win, _) in enumerate(wins):
            if (y, win) not in memo:
                r, u = np.random.default_rng(hash((int(y), int(win[:4]))) % 999), up_of(y, win)
                memo[y, win] = {t: u.get(t, 0) + r.normal(0, noise) for t in T}
            x = memo[y, win]
            out.append((kind, n, y, win, i, " ".join(refs), 9000, 700 + T.index(i), np.nan if (kind, i, win) in bad else x[i] - np.mean([x[j] for j in refs])))
    return pd.DataFrame(out, columns=["種類", "分け方", "組", "窓", "i", "相手", "基準の行", "窓の行", "m"])


with tempfile.TemporaryDirectory() as d_:
    null = rows("変化の無い年", lambda y, win: {"T13": .04} if win == "2021-10" else {}, bad=(("早い 3 基", "T05", "2017"),))
    null.to_csv(os.path.join(d_, "n.csv"), index=False)

    def go(name, u1, u2, change=lambda r: r, base=None):
        r = change(rows("本番", lambda y, win: {"2022-10": u1, "2023-10": u2}.get(win, {"T05": .5})))
        f = [os.path.join(d_, name + k) for k in (".csv", ".json")]
        r.to_csv(f[0], index=False)
        if base is not None:
            base.to_csv(os.path.join(d_, name + "_n.csv"), index=False)
        Z.decide(os.path.join(d_, "n.csv" if base is None else name + "_n.csv"), *f)
        return json.load(open(f[1], encoding="utf-8"))
    R = go("戻る", up, {})
    j = R["判定"]
    v = list(j.values())[3:]
    check("上がって戻る作り物：見えた・札なし・札 ③ の線は変化の無い年の値から", list(j.values())[0] is True and list(j.values())[1] == [False] * 3 and list(j.values())[2] == Z.widest(R["変化の無い年"]))
    check("上がって戻る作り物：判定 1・2 とも「はい」・境目でない・1 基抜きで変わらない・東を抜いても「はい」", v[:3] == [True] * 3 and v[3] == [False, False] and v[4] == [[], []] and j["_東の 5 基を数えない時"]["答え（1・2・両方）"] == [True] * 3 and abs(R["本番"]["2022-10"]["D %"] - 3) < .6 and abs(R["本番"]["2023-10"]["D %"]) < .6 and close(R["本番"][Z.DIFF]["D %"], R["本番"]["2022-10"]["D %"] - R["本番"]["2023-10"]["D %"]))
    z = R["本番"]["1 基抜き（窓 1・窓 2・差）"]
    check("1 基抜き：18 基の D と p（窓 1・窓 2・差）。作り物では、どれを抜いても D は +3% の近く・p は 0.05 以下", set(z) == set(names) and all(abs(x["D %"][0] - 3) < 1 and close(x["D %"][2], x["D %"][0] - x["D %"][1]) and x["片側 p"][0] <= .05 and abs(x["D %"][1]) < 1 for x in z.values()))
    check("添える数：風車ごとの m・窓の行・変化の無い年は 5 組・T13 の上がり・参考の値と相手と行・値の無い年は None", abs(R["本番"]["風車ごとの m %（相手はもう片方の群）"]["2022-10"]["T01"] - 3) < 1.5 and R["本番"]["風車ごとの窓の行"]["2022-10"]["T07"] == 706 and set(R["変化の無い年"]) == set(Z.NULL) and Z.DIFF in R["変化の無い年"]["2019"]["群"] and Z.DIFF not in R["変化の無い年"]["2020"]["東なし"] and len(R["変化の無い年：判定 1・2 が両方「はい」になる割合"]) == 4 and R["変化の無い年：判定 1・2 が両方「はい」になる割合"]["2017"]["東なし"] == Z.twice(Z.tables(null, "東なし", "2017", ("2018-10", "2019-10")), Z.splits("東なし", "変化の無い年"))
          and (lambda e: abs(e["本番"]["T05"]["2022"]["上がり %"] - 50) < 2 and e["本番"]["T01"]["2022"]["相手"] == "T07 T09 T11 T12" and e["変化の無い年"]["T05"]["2017"] == {"上がり %": None, "相手": "T07 T09 T11 T12 T14 T16 T18", "窓の行": 704} and len(e["変化の無い年"]["T02"]) == 5)(R["参考：作業が始まっていない相手だけで見込んだ 3 基（30 日）"]))
    x = R["物差しの確かめ：T13 の上がり %（窓 2021-10 が改修の後・ほかは変化の無い年）"]
    e = null[null["種類"] == "T13"].set_index(["組", "窓", "分け方"])["m"]
    check("T13 の上がり：9 つの窓・相手の群と、基準と窓を取り違えない・改修の後の窓は +4% の近く", len(x) == 9 and all(close([x[f"基準 {y}-07・窓 {v}"][f"相手が群 {k}"]], [100 * e[y, v, k]]) for y, v, k in e.index) and abs(e["2020", "2021-10", "A"] - e["2020", "2021-10", "B"]) > 1e-4 and all(abs(u - 4) < 1.2 for u in x["基準 2020-07・窓 2021-10"].values()))
    q = R["変化の無い年"]["2016"]
    M, E_ = (Z.tables(null, k, "2016", ("2017-10", "2018-10"))["2017-10"] for k in ("群", "東なし"))
    sn = Z.splits("東なし", "変化の無い年")
    check("変化の無い年の添える数：18 基と、東なしの 13 基の、D・p・見分けられる割合", M.shape == (100, 18) and E_.shape == (100, 13) and q["群"]["2017-10"] == {**Z.cell(M, SN), "見分けられる割合": Z.power(M, SN)} and q["東なし"]["2017-10"] == {**Z.cell(E_, sn), "見分けられる割合": Z.power(E_, sn)} and close(Z.power(E_, sn)["2%"], slow(E_, .02, sn)))
    n2 = rows("変化の無い年", lambda y, win: {t: .05 for t in Z.A} if win == "2017-10" else {})
    v = list(go("幅の中", up, {}, base=n2)["判定"].values())
    check("判定は両方「はい」でも、変化の無い年の幅を越えなければ、札 ③ が付いて「見えた」にしない", v[3:6] == [True] * 3 and v[1][2] is True and v[0] is False)
    v = list(go("戻らない", up, up)["判定"].values())
    check("上がったままの作り物：1 だけ「はい」＝見えたにはならない", v[3:6] == [True, False, False] and v[0] is False)
    v = list(go("無し", {}, {})["判定"].values())[3:]
    check("何も入れない作り物：両方とも「はい」にはならない", v[2] is False)
    j = go("1基で消える", {**up, "T01": -1.0}, {})
    k = j["判定"]
    check("1 基（T01）が大きく下がって差が消えた作り物：答えは「いいえ」・T01 を相手からも外すと D は +3% に戻り、1 基抜きの p は元の入れ替えの分布に当てたもの", list(k.values())[3] is False and abs(j["本番"]["1 基抜き（窓 1・窓 2・差）"]["T01"]["D %"][0] - 3) < 1 and j["本番"]["2022-10"]["D %"] < 0)
    m1 = [float(x) for x in j["本番"]["1 基抜き（窓 1・窓 2・差）"]["T01"]["片側 p"]]
    r1 = pd.read_csv(os.path.join(d_, "1基で消える.csv"), dtype={"分け方": str, "組": str, "窓": str}, float_precision="round_trip")
    u = [Z.spread(v, S) for v in Z.tables(r1, "群", "2021", ("2022-10", "2023-10")).values()]
    check("1 基抜きの p：抜いた D 以上になる入れ替えの割合（自分も数える）", close(m1, [(1 + (x[1:] >= v - 1e-12).sum()) / 200 for v, x in zip(Z.left(r1, "T01", ("2022-10", "2023-10")), u)]))
    j = go("1基で変わる", {**up, "T01": .9}, {})["判定"]
    check("1 基抜きで答えが変わる風車：抜いた p と元の p が、0.05 の違う側にあるものだけ", (lambda f, z, m: f == [[t for t in sorted(z) if (z[t]["片側 p"][k] <= .05) != (m[k] <= .05)] for k in (0, 2)] and any(f))(j["_1 基抜きで答えが変わる風車（1・2）"], (lambda r: r["1 基抜き（窓 1・窓 2・差）"])(json.load(open(os.path.join(d_, "1基で変わる.json"), encoding="utf-8"))["本番"]), [json.load(open(os.path.join(d_, "1基で変わる.json"), encoding="utf-8"))["本番"][k]["片側 p"] for k in ("2022-10", "2023-10", Z.DIFF)]))
    j = go("東で消える", {**up, **{t: -1.0 for t in ("T17", "T18", "T19", "T21")}}, {})["判定"]
    check("東の 4 基が下がって差が消えた作り物：東を、数える側からも相手からも外せば「はい」に戻る（全体は見えたにしない）", list(j.values())[3:6] == [False] * 3 and list(j.values())[0] is False and j["_東の 5 基を数えない時"]["答え（1・2・両方）"] == [True] * 3)
    one_ = lambda f: lambda r: f(r.reset_index(drop=True))
    check("本番の表：欠け・重なり・知らない窓・相手の取り違え・値の無い行・写しで埋めた行で止まる", all(stops(go, f"壊れ{n}", up, {}, one_(f)) for n, f in enumerate((lambda r: r.iloc[1:], lambda r: pd.concat([r, r.iloc[:1]]), lambda r: r.assign(窓=["2024-10", *r["窓"].iloc[1:]]), lambda r: r.assign(相手=[r["相手"].iloc[-1], *r["相手"].iloc[1:]]), lambda r: r.assign(m=[np.nan, *r["m"].iloc[1:]]), lambda r: pd.concat([r.iloc[1:], r.iloc[1:2]])))))
    check("変化の無い年の表が欠けていても止まる", stops(go, "年の欠け", up, {}, lambda r: r, null.iloc[1:]))
print(f"\n{OK[0]}/{OK[1]}")
raise SystemExit(OK[0] != OK[1])
