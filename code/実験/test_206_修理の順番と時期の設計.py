"""206 の試験（作り物のデータと、公開の座標の表だけ）。使い方：.venv/bin/python -I 実験/test_206_修理の順番と時期の設計.py"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z = load("m206", "206_修理の順番と時期の設計.py")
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
# --- 1. 期間・予定・組
check("月の行：2016-01 から 2017-01 までは 366 日 × 144・終わりの月は入らない", len(Z.rows("2016-01", "2016-01", "2017-01")) == 366 * 144 and Z.rows("2016-01", "2016-02", "2016-03")[0] == 31 * 144)
check("直す月：一斉は真ん中・2 回は 3 分の 1 ごと・4 回は 5 分の 1 ごと", [Z.times(d, 24) for d in Z.DESIGNS] == [[12], [8, 16], [5, 10, 14, 19]] and [Z.times(d, 12) for d in Z.DESIGNS] == [[6], [4, 8], [2, 5, 7, 10]])
check("使う期間：学ぶ 12 か月と試験の 24 か月が、どの始まりでも使う期間に入る・Hill は 2021-09 より前・Amalia は 2015-10 より前", all(Z.month(b) + 36 <= Z.month(S["end"]) for S in Z.SITES.values() for b in S["starts"]) and Z.SITES["Hill"]["end"] == "2021-09" and Z.SITES["Amalia"]["end"] == "2015-10")
H_ = Z.teams("Hill")
check("組：くじは始まり × n ごとに 12 組（判定の n は 30 組）・近い所からは判定の n だけ 20 組・どの組も n 基で重なりが無い・同じ組ばかりではない", len(H_) == 4 * (3 * 12 + 30 + 20) and all(len(set(t[4])) == t[1] for t in H_) and {t[1] for t in H_ if t[2] == "近い所から"} == {8} and len({t[4] for t in H_ if t[2] == "くじ" and t[1] == 8}) > 110 and len(Z.teams("Amalia")) == 48)
D_ = Z.near("Hill")
far_ = lambda t: D_[np.ix_(t, t)].max()
check("近い所からの組は、くじの組より、いちばん遠い 2 基の距離が短い（中央値）・距離は対称で自分とは 0", np.median([far_(t[4]) for t in H_ if t[2] == "近い所から"]) < .8 * np.median([far_(t[4]) for t in H_ if t[2] == "くじ" and t[1] == 8]) and close(D_, D_.T) and close(np.diag(D_), 0) and Z.near("Pen").shape == (14, 14))
g = np.random.default_rng(0)
p4, p1 = Z.plans([1, 3, 4, 6, 7, 8, 9, 10], 12, "4 回", 24, g), Z.plans([1, 3, 4], 12, "一斉", 24, g)
check("予定：4 回は 2 基ずつ・待つ風車は 24（直さない）・くじで 5 通り違う／一斉は 1 通りで全部 12", len(p4) == 5 and all(sorted(p[[1, 3, 4, 6, 7, 8, 9, 10]]) == [5, 5, 10, 10, 14, 14, 19, 19] and (np.delete(p, [1, 3, 4, 6, 7, 8, 9, 10]) == 24).all() for p in p4) and len({tuple(p) for p in p4}) > 1 and len(p1) == 1 and p1[0].tolist() == [24, 12, 24, 12, 12] + [24] * 7)
p7 = Z.plans(list(range(7)), 14, "4 回", 24, g)[0][:7]
check("割り切れない 7 基を 4 回：どの回も 1 基か 2 基", sorted(np.unique(p7, return_counts=True)[1].tolist()) == [1, 2, 2, 2])
P = Z.swaps(9)
check("札の入れ替え：0 番は実際のまま・999 回・どれも並べ替え", P.shape == (1000, 9) and P[0].tolist() == list(range(9)) and (np.sort(P, 1) == np.arange(9)).all())

# --- 2. 推定と片側 p を、定義どおりの解き方と比べる
N, T = 9, 12
w = g.uniform(1, 3, (N, T))
w[2, :4] = w[5, 7] = 0                                                    # 使えない月
e_, s_ = g.normal(0, .02, (N, T)), g.uniform(.5, .9, (N, T))
plan = np.full(N, T)
plan[[0, 3, 5, 7]] = 6, 6, 3, 9
r, c, M = Z.maker(w)


def lsq(y, st):
    """風車ごと・月ごとの切片と、直した後の印を並べて、重みつきの最小二乗をそのまま解く"""
    x = (c >= np.array(st)[r]).astype(float)
    A = np.column_stack([x, *(r == k for k in range(N)), *(c == k for k in range(T))]).astype(float)
    q = np.sqrt(w[r, c])
    return np.linalg.lstsq(A * q[:, None], y * q, rcond=None)[0][0]


got = Z.test(e_[r, c], s_[r, c], M, r, c, plan, Z.swaps(N)[:200])
y = lambda k: (1 + e_[r, c]) * (1 + k * s_[r, c] * (c >= plan[r])) - 1
B = {k: np.array([lsq(y(k), plan[q]) for q in Z.swaps(N)[:200]]) for k in (0, .03, .08)}
check("推定 β：行列で出した値が、切片を全部並べた最小二乗と同じ（使えない月があっても）", close(got[2], B[0][0]) and close(got[2] + .08 * got[1], B[.08][0]))
check("片側 p：1 回ずつ解き直して数えた割合と同じ（上がり 0・3・8%）", all(close(got[0][Z.KS.index(k)], np.mean(v >= v[0] - 1e-12)) for k, v in B.items()))
check("直した後の月が 1 つも使えない予定は、数えない", Z.test(e_[r, c], s_[r, c], M, r, c, np.full(N, T), Z.swaps(N)[:5]) is None)
check("8 割に届く上がり：きざみの間は直線・届かなければ値なし・初めから届けば 0", close(Z.reach([0, .2, .4, .6, .7, .9, 1, 1, 1, 1, 1]), 2.25) and Z.reach([.1] * 11) is None and Z.reach([.9] * 11) == 0)

# --- 3. 見込みと、月ごとの合計（1 年と 24 か月・5 基）
n_ = len(Z.rows("2016-01", "2016-01", "2019-01"))
wind = g.uniform(200, 2300, n_)
pw = np.minimum(wind[:, None] * (1 + g.normal(0, .02, (n_, 5))), 2300).astype(np.float32)
ok = np.ones((n_, 5), bool)
feb = Z.rows("2016-01", "2017-02", "2017-03")
pw[feb, 0] *= .9
ok[Z.rows("2016-01", "2017-03", "2017-04"), 0] = False
pw[:, 4] = 9999                                                           # 直した組の風車の値は、見込みに入ってはいけない
Z.G.clear()
Z.G.update(power=pw, ok=ok, dir=np.full(n_, 200.0), rated=2300.0, first="2016-01")
m, cnt, A, F, low = Z.monthly(0, [1, 2, 3], "2016-01")
check("月ごとの表：学ぶのは最初の 12 か月だけ・2 か月目（2017-02）だけ −10%・使えない月は行 0・行の数は月の日数 × 144", m == 366 * 144 and cnt[0] == 31 * 144 and cnt[2] == 0 and abs(A[1] / F[1] - .9) < .01 and abs(A[0] / F[0] - 1) < .01 and cnt[-1] == 31 * 144 and len(cnt) == 24)
jan = Z.rows("2016-01", "2017-01", "2017-02")
check("低い行：実際の出力が定格の 97%（2,231 kW）より低い行の合計", close(low[0], pw[jan, 0][pw[jan, 0] < 2231].astype(float).sum(), 1e-3) and 0 < low[0] < A[0])
Z.G["ok"] = np.where(np.arange(n_)[:, None] < 366 * 144, False, ok)
check("学ぶ行が足りない風車は、値を出さない", Z.monthly(0, [1, 2, 3], "2016-01")[1].sum() == 0)
Z.G["ok"] = np.where((np.arange(n_)[:, None] >= 431) & (np.arange(n_)[:, None] < 366 * 144), False, ok)
check("学ぶ行が 431 では値を出さない・学んだ行の数は残す", (lambda v: v[0] == 431 and v[1].sum() == 0)(Z.monthly(0, [1, 2, 3], "2016-01")))
Z.G["ok"] = ok.copy()
Z.G["ok"][jan[:1000], 1] = Z.G["ok"][jan[:1000], 2] = False
check("相手の半分に満たない行は使わない（3 基のうち 1 基だけの 1,000 行）", Z.monthly(0, [1, 2, 3], "2016-01")[1][0] == 31 * 144 - 1000)
Z.G["ok"] = ok
real, seen_ = Z.monthly, []
Z.monthly = lambda i, refs, b: (seen_.append((i, refs, b)), (1, *np.zeros((4, 24))))[1]
[Z.one(("2016-01", 2, "くじ", 0, (0, 4), i)) for i in (0, 1)]
Z.monthly = real
check("見込みに使う相手：直す風車 0 には待つ組の全部（1・2・3）・待つ風車 1 には自分以外の待つ組（2・3）", seen_ == [(0, [1, 2, 3], "2016-01"), (1, [2, 3], "2016-01")])
row = Z.one(("2016-01", 2, "くじ", 0, (0, 4), 0))
check("1 基の仕事：直す組（0・4）を相手に入れない・直す印・24 行", len(row) == 24 and row[0][5] == 1 and abs(row[0][9] / row[0][10] - 1) < .01 and Z.one(("2016-01", 2, "くじ", 0, (0, 4), 1))[0][5] == 0)


# --- 4. 判定まで（小さい発電所の設定に替えて、作り物の表で）
class Alone:
    def __init__(self, *a):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def imap(self, f, xs, chunksize=1):
        return map(f, xs)


Z.get_context = lambda _: type("並列なし", (), {"Pool": Alone})
keep = {s: Z.SITES[s] for s in ("Hill", "Pen")}
Z.SITES = {"Hill": {**keep["Hill"], "n": (8,), "more": 6, "close": 6}, "Pen": {**keep["Pen"], "n": (7,), "more": 6, "close": 6}}


def table(noise=.01, drift=0.0, seed=1):
    """月ごとの表。noise＝月ごとの揺れ・drift＝風車ごとの、年あたりの傾き"""
    g, out = np.random.default_rng(seed), []
    for site in Z.SITES:
        for b, n, how, k, team in Z.teams(site):
            N = len(Z.SITES[site]["names"])
            e = g.normal(0, noise, (N, 24)) + g.normal(0, .02, (N, 1)) + g.normal(0, .01, (1, 24)) + drift * g.normal(0, 1, (N, 1)) * np.arange(24) / 12
            for i in range(N):
                out += [(site, b, n, how, k, i, int(i in team), 50000, q, 4000, 1e6 * (1 + e[i, q]), 1e6, .7e6 * (1 + e[i, q])) for q in range(24)]
    return pd.DataFrame(out, columns=["発電所", "始まり", "n", "選び方", "組", "風車", "直す", "学んだ行", "月", "行", "実際", "見込み", "低い"])


with tempfile.TemporaryDirectory() as tmp:
    def go(name, d):
        a, b = os.path.join(tmp, name + ".csv"), os.path.join(tmp, name + ".json")
        d.to_csv(a, index=False)
        Z.decide(a, b)
        return json.load(open(b, encoding="utf-8"))
    d = table()
    J = go("揺れだけ", d)
    v = J["発電所ごと"]["Hill"]["8 基・くじ"]["24 か月"]
    check("何も無い時に鳴る割合：一斉の 24 予定で 2 割を越えない・4 回は 5 通りずつ数える", v["一斉"]["上がりごとの「言える」割合"][0] <= .2 and v["一斉"]["数えた予定"] == 24 and v["4 回"]["数えた予定"] == 120 and v["4 回"]["上がりごとの「言える」割合"][0] <= .12)
    check("月ごとに独立な揺れなら、一斉と 4 回の差は 0.2 ポイントより小さい・24 か月の方が 12 か月より小さい上がりに届く・入れた上がりの約 7 割が推定に出る", abs(v["一斉"]["k80 %"] - v["4 回"]["k80 %"]) < .2 and v["一斉"]["k80 %"] < J["発電所ごと"]["Hill"]["8 基・くじ"]["12 か月"]["一斉"]["k80 %"] and abs(v["一斉"]["入れた上がりが推定に出る割合（中央値）"] - .7) < .02)
    check("割合は上がりとともに増え、きざみは 11 個", all(a <= b + .05 for a, b in zip(v["一斉"]["上がりごとの「言える」割合"], v["一斉"]["上がりごとの「言える」割合"][1:])) and len(J["上がりのきざみ %"]) == 11 and v["一斉"]["上がりごとの「言える」割合"][-1] == 1)
    key_, t_ = next(iter(d[d["発電所"] == "Pen"].groupby(["発電所", "始まり", "n", "選び方", "組"])))
    thin = (t_["風車"] == 2) & (t_["月"].isin([3, 4]))
    a_, b_ = (Z.judge_team((key_, t_.assign(行=np.where(thin, 431, t_["行"]), 実際=np.where(thin, t_["実際"] * q_, t_["実際"])))) for q_ in (1, 5))
    check("行が 431 の月は使わない（その月の値が 5 倍でも、答えは同じ）・使えた割合が減る", a_ == b_ and abs(a_[0][9] - (1 - 2 / (14 * 24))) < 1e-12)
    j_ = v["4 回"]
    check("散らばりからの k80：何も入れない時の推定の SD × 2.486 ÷ 推定に出る割合・数えた k80 と 3 割の中で合う・使えた割合は 1", close(j_["散らばりからの k80 %"], 2.486475 * j_["何も入れない時の推定の平均と SD %"][1] / j_["入れた上がりが推定に出る割合（中央値）"], 1e-4) and abs(j_["散らばりからの k80 %"] / j_["k80 %"] - 1) < .3 and j_["使えた（風車・月）の割合"] == 1)
    big = go("大きい揺れ", table(noise=.2))["発電所ごと"]["Pen"]["7 基・くじ"]["12 か月"]["4 回"]
    check("揺れが大きくて届かない時は、k80 は値なし", big["k80 %"] is None)
    check("表の組の欠け・重なり・値なし・直す印の違いで止まる", stops(go, "欠け", d.iloc[1:]) and stops(go, "重なり", pd.concat([d.iloc[1:], d.iloc[1:2]])) and stops(go, "値なし", d.assign(実際=[np.nan, *d["実際"].iloc[1:]])) and stops(go, "印", d.assign(直す=1 - d["直す"])))
FAIR = "比べられるか（何も無い時に鳴る割合が 10% 以下）"
box = lambda a, b, n=.05, c=None: {"一斉": {"k80 %": a, FAIR: n <= Z.NOISY, "散らばりからの k80 %": a or 9}, "4 回": {"k80 %": b, FAIR: True, "散らばりからの k80 %": b if c is None else c}}
mk = lambda h, p: list(Z.verdict({"Hill": {"8 基・くじ": {"24 か月": box(*h)}}, "Pen": {"7 基・くじ": {"24 か月": box(*p)}}}).values())
check("判定 1：2 か所とも 0.3 以上小さい時だけ「はい」・片方だけなら「いいえ」・反対の印", mk((2.5, 2.2), (2.0, 1.6))[0] is True and mk((2.5, 2.2), (2.0, 1.8))[0] is False and mk((2.0, 2.3), (1.5, 1.9))[3] is True and mk((2.0, 2.3), (1.5, 1.7))[3] is False)
check("判定 1：数えた値だけが 0.3 小さく、散らばりからの値が小さくない時は「いいえ」（検定の鳴りやすさの違いで「はい」にしない）", mk((2.5, 2.1, .05, 2.4), (2.0, 1.6))[0] is False and mk((2.0, 2.4, .05, 2.1), (1.5, 1.9))[3] is False)
none = lambda a, b, c=8.0, d=7.6: {"Hill": {"8 基・くじ": {"24 か月": {k: {**v, "散らばりからの k80 %": e} for (k, v), e in zip(box(a, b).items(), (c, d))}}}, "Pen": {"7 基・くじ": {"24 か月": {k: {**v, "散らばりからの k80 %": e} for (k, v), e in zip(box(a, b).items(), (c, d))}}}}
said = lambda *a: [list(Z.verdict(none(*a)).values())[j] for j in (0, 3)]
check("届かない k80（8% を越える）を数に置き換えない：一斉だけ届かず 4 回が 8.0% なら、判定 1 は決められない（値なし）", said(None, 8.0) == [None, False])
check("同：一斉だけ届かず 4 回が 7.7% なら「はい」・7.8% なら決められない", said(None, 7.7) == [True, False] and said(None, 7.8)[0] is None)
check("同：4 回だけ届かない時は「いいえ」・反対の印は 7.7% で付く", said(7.7, None, 7.6, 8.0) == [False, True] and said(7.8, None, 7.6, 8.0) == [False, None])
check("同：両方とも届かない時は決められない・散らばりからの差が足りなければ「いいえ」・差は値なし", said(None, None)[0] is None and said(None, 5.0, 8.0, 7.9)[0] is False and list(Z.verdict(none(None, 5.0)).values())[1] == {"Hill": None, "Pen": None} and list(Z.verdict(none(None, 5.0)).values())[4] == {"Hill": False, "Pen": False})
check("判定 2：2 か所とも 2.2% 以下の時だけ「はい」・届かない（値なし）は「いいえ」", mk((2.2, 3), (1.5, 3))[5] is True and mk((2.3, 3), (1.5, 3))[5] is False and mk((None, 3), (1.5, 3))[5] is False)
check("鳴りやすすぎる時は、答えない（値なし）", mk((2.2, 2, .11), (1.5, 1))[0] is None and mk((2.2, 2, .11), (1.5, 1))[5] is None and mk((2.2, 2, .10), (1.5, 1))[5] is True)
check("境目：差 −0.2〜−0.4・k80 2.0〜2.4", mk((2.4, 2.1), (1.5, 1.5))[4] == {"Hill": True, "Pen": False} and mk((2.4, 2.1), (1.5, 1.5))[7] == {"Hill": True, "Pen": False})
print(f"\n{OK[0]}/{OK[1]}")
raise SystemExit(OK[0] != OK[1])
