"""162 の試験（作り物のデータだけ）。使い方：OMP_NUM_THREADS=1 .venv/bin/python -I 実験/test_162_読みが動いた時の感度.py"""
import importlib.util
import os
import types

os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m162", os.path.join(HERE, "162_読みが動いた時の感度.py"))
K = importlib.util.module_from_spec(s_)
s_.loader.exec_module(K)
C = K.C
N = [0, 0]


def check(name, ok):
    N[0] += bool(ok)
    N[1] += 1
    print("○" if ok else "×", name, flush=True)


def stops(f, *a):
    try:
        f(*a)
    except SystemExit as e:
        return "止める" in str(e)
    return False


# --- 1. 見込みの出し直し：δ＝0 は 92 の one と同じ・δ は比べる期間の風速だけに掛かる・向きが正しい
rng = np.random.default_rng(58)
n = (365 + 365) * 144                                                       # 2018・2019 年
w = np.clip(np.abs(np.convolve(rng.normal(0, 1, n + 71), np.ones(72) / 8.5, "valid")) * 4 + 4, 0, 25)
h = types.SimpleNamespace(T=["T1", "T2"], RATED=2000.0, shape=lambda p: np.clip((2000.0 - p) / 400, 0, 1), change=lambda p, k, t: p)
wind = np.column_stack([w * (1 + rng.normal(0, .02, n)) for _ in range(2)])
p = np.clip(2000 * (w[:, None] / 11) ** 3, 0, 2000) * np.ones((1, 2))
ok = rng.random((n, 2)) > .05
put = lambda wd: C.put(h, 2018, wd, p.astype(np.float32), ok, rng2.uniform(0, 360, n), np.full(n // 6, 1.22))
rng2 = np.random.default_rng(1)
put(wind)
r = K.one((0, "2018-01", "2019-01"))
q = C.one((0, "2018-01", 12, [("g1", "2019-01", 12)]))[0]
check("δ＝0 は、92 の one の 実際・見込み・行の数と同じ", r["見込み_0"] == q["見込み"] and r["実際"] == q["実際"] and (r["n_b"], r["n_e"]) == (q["n_b"], q["n_e"]))
late = np.arange(n) >= 365 * 144
moved = wind.copy()
moved[late] *= 1.01
rng2 = np.random.default_rng(1)
put(moved)
q1 = C.one((0, "2018-01", 12, [("g1", "2019-01", 12)]))[0]
check("δ＝+1% は、比べる年の風速の配列に直接 1.01 を掛けて 92 で出した見込みと同じ", np.isclose(r["見込み_0.01"], q1["見込み"], rtol=1e-12))
v = [r[f"見込み_{d:g}"] for d in K.DELTAS]
check("読みが高いほど、見込みは大きい（＝ずれは低下の向き）", all(a < b for a, b in zip(v, v[1:])))
rng2 = np.random.default_rng(1)
put(wind)
t = C.rows("2019-01", 12, 0)
y = p[t, 0].astype(np.float32).astype(float)
check("s は、使った行の発電量のうち定格の 97% より低い行の割合", np.isclose(r["s"], y[y < 1940].sum() / y.sum()) and 0 < r["s"] < 1)
ok2 = ok.copy()
ok2[365 * 144 + 3000:, 0] = False
C.G["ok"] = ok2
short = K.one((0, "2018-01", "2019-01"))
check("比べる行が足りない時は、値なし", np.isnan(short["見込み_0"]) and np.isnan(short["実際"]) and np.isnan(C.one((0, "2018-01", 12, [("g1", "2019-01", 12)]))[0]["見込み"]))

# --- 2. 組：段階 22 の g＝1 と同じ数
check("組の数：Hill 15 × 21・Pen 15 × 14・Kel 21 × 6", [len(K.plan(s)) for s in C.SITES] == [15 * 21, 15 * 14, 21 * 6] and K.plan("Kelmarsh")[0][1:] == ("2018-01", "2019-01"))

# --- 3. ずれ・換算・警報（手計算）
mk = lambda f0, f1: {"実際": 100.0, "s": .8, **{f"見込み_{d:g}": f0 * (1 + d) for d in K.DELTAS}, "見込み_0": f0, "見込み_0.01": f1, **{f"曲線_{d:g}": 1 / (1 - 2 * d) for d in K.DELTAS if d}}
d = pd.DataFrame([dict(b=f"20{10 + j}-01", a=f"20{11 + j}-01", turbine=t_, **mk(f0, f0 / .98)) for j, f0 in enumerate((100.0, 101.0, 99.0, 100.0)) for t_ in ("T1", "T2", "T3")])
E = K.shift(d, .01, .03)
check("ずれ＝実際 × (1−k·s) ÷ 見込み(δ) − 1 の中央値", np.allclose(E.to_numpy(), [100 * .976 * .98 / f - 1 for f in (100, 101, 99, 100)]))
odd = pd.DataFrame([dict(b="2018-01", a="2019-01", turbine=t_, **mk(f, f)) for t_, f in (("T1", 100.0), ("T2", 101.0), ("T3", 130.0))])
check("風車ごとのずれの中央値（平均ではない）", np.isclose(K.shift(odd, 0.0, 0.0).iloc[0], 100 / 101 - 1))
T = K.table(d)
S = np.sqrt(np.mean([0, (100 / 101 - 1) ** 2, (100 / 99 - 1) ** 2, 0]))
lim = -1.645 * S
want = sum(100 * .98 / f - 1 < lim for f in (100, 101, 99, 100))
check(f"閾値は δ＝0・k＝0 から・δ＝+1% だけの警報 {want}/4", T["閾値%"] == round(100 * lim, 2) and T["警報の数（行＝読みの動き δ・列＝低下 k）"]["+1%"]["0%"] == want and T["警報の数（行＝読みの動き δ・列＝低下 k）"]["+0%"]["0%"] == sum(100 / f - 1 < lim for f in (100, 101, 99, 100)))
check("換算：見込みが 1/0.98 倍なら、2% ÷ 0.8 ＝ 2.5% の低下と同じ", T["同じずれになる、定格より下の低下%（風車ごとの中央値・10〜90 点）"]["+1%"] == [2.5, 2.5, 2.5] and np.isclose(K.shift(d, 0.0, .025).iloc[0], K.shift(d, .01, 0.0).iloc[0]))

check("平均曲線からの換算：読みの 1% で 2% ÷ 0.8 ＝ 2.5%・比例と対称の確かめは 1", T["同じ換算を、基準の年の風速の帯ごとの平均曲線から出した値%（中央値）"]["+1%"] == 2.5 and T["比例の確かめ（平均曲線）"] == {"0.5% の 2 倍 ÷ 1%": 1.0, "2% の半分 ÷ 1%": 1.0, "−1% の大きさ ÷ +1%": 1.0})
check("比例の確かめ：0.5% で 1・1% で 2.5・2% で 4・−1% で −2 なら、0.8・0.8・0.8", K.ratios({"+0.5%": 1.0, "+1%": 2.5, "+2%": 4.0, "-1%": -2.0}) == {"0.5% の 2 倍 ÷ 1%": .8, "2% の半分 ÷ 1%": .8, "−1% の大きさ ÷ +1%": .8})
vv = np.concatenate([np.full(30, 5.1), np.full(30, 6.2), np.full(5, 7.0)])
cv, cp = K.curve(vv, vv * 100)
check("平均曲線：帯ごとの平均・行の少ない帯は使わない", np.allclose(cv, [5.1, 6.2]) and np.allclose(cp, [510, 620]))
big = np.interp(wind[C.rows("2019-01", 12, 0), 0], np.arange(0, 26, .05), np.clip(2000 * (np.arange(0, 26, .05) / 11) ** 3, 0, 2000))
rise = np.interp(wind[C.rows("2019-01", 12, 0), 0] * 1.01, np.arange(0, 26, .05), np.clip(2000 * (np.arange(0, 26, .05) / 11) ** 3, 0, 2000))
C.G["ok"] = ok
good = K.one((0, "2018-01", "2019-01"))
check(f"平均曲線の 1% の比（{good['曲線_0.01']:.4f}）は、作り物の本当の曲線の比（{rise.sum() / big.sum():.4f}）に近い", abs((good["曲線_0.01"] - 1) / (rise.sum() / big.sum() - 1) - 1) < .15)
hb = [str(np.datetime64("2016-01", "M") + 3 * j) for j in range(15)]
hd = pd.DataFrame([dict(b=b_, a=str(np.datetime64(b_, "M") + 12), turbine="T1", **mk(104.0 if K.crossing(b_) else 100.0, 105.0)) for b_ in hb])
zc = K.crossed(hd)
check("またぐ 7 組だけ：低下なしのずれ −3.85%・読みが 2% 低ければ −1.89%・閾値は 15 組から", zc["+0%"] == {"ずれ%（中央値・最小・最大）": [-3.85] * 3, "警報・組": [0 if 100 / 104 - 1 >= -1.645 * np.sqrt(7 / 15) * (1 - 100 / 104) else 7, 7]} and zc["-2%"]["ずれ%（中央値・最小・最大）"][0] == round(100 * (100 / 104 / .98 - 1), 2))
check("またぐ組の閾値は 15 組から（−4.32%）：+1% のずれ −4.76% は警報になる（7 組だけで作ると −6.33% で鳴らない）", zc["+1%"]["警報・組"] == [7, 7])

# --- 4. 照合：段階 22 と違えば止まる
x = pd.DataFrame([dict(b="2018-01", a="2019-01", turbine=t_, n_b=7000, n_e=7000, 実際=1.0, 見込み_0=2.0) for t_ in ("T1", "T2")])
o = x.rename(columns={"見込み_0": "見込み"}).assign(名前="g1")
check("段階 22 と同じなら行の数・組・行の数・実際・見込みのどれか 1 つでも違えば止まる", K.same_as_22(x, o) == 2 and all(stops(K.same_as_22, x, o.assign(**{c: o[c] * (1 + 1e-9)})) for c in ("n_b", "n_e", "実際", "見込み")) and stops(K.same_as_22, x, o.head(1)) and stops(K.same_as_22, x.assign(見込み_0=[2.0, np.nan]), o))
check("Hill のまたぐ組は 7 つ", sum(K.crossing(str(np.datetime64("2016-01", "M") + 3 * j)) for j in range(15)) == 7 and not K.crossing("2018-04") and not K.crossing("2016-04"))


# --- 5. 判定の境目
def site(a, b, k, m=20):
    w = {x: {f"{100 * v:g}%": 0 for v in K.KS} for x in ("+1%", "-1%")}
    w["+1%"]["0%"], w["-1%"]["3%"] = a, b
    return {"組": m, "警報の数（行＝読みの動き δ・列＝低下 k）": w, "_換算の丸め前%": {"+1%": k}}


z = lambda h_, p_, k_: [v for k, v in K.judge({"HillOfTowie": h_, "Penmanshiel": p_, "Kelmarsh": k_}).items() if not k.startswith("_")]
check("はい：半分ちょうどの 2 か所・Pen と Kel が 8 割ちょうど（Hill は見ない）・3 か所とも 1.85% ちょうど", z(site(0, 0, 50 * K.HEAVY), site(10, 16, 1.86), site(10, 16, 1.86)) == [True, True, True])
check("いいえ：1 か所だけ・Kel が 8 割未満・1 か所が 1.846%（丸めると 1.85 になる値。Codex round-65 の例）", z(site(9, 20, 1.846), site(10, 16, 3), site(9, 15, 3)) == [False, False, False])
def say(c1, half=1.0, two=1.0, cur=None):
    return {"_換算の丸め前%": {"+0.5%": half * c1 / 2, "+1%": c1, "+2%": two * c1 * 2}, "_平均曲線の丸め前%": {"+1%": cur or c1}}


rr = lambda *a: list(K.reading(dict(zip(("a", "b", "c"), a))).values())
check("添える言い方：境目は 1.65〜2.05・2 割のずれで「決められない」", rr(say(1.646), say(1.66), say(2.04)) == [["b", "c"], [], [], "回帰の段の影響は、決めた幅の中"] and rr(say(2.5, half=.79), say(2.5, two=1.21), say(2.5, cur=3.01))[1:] == [["a", "b"], ["c"], "決められない（回帰の段の影響）"] and rr(say(2.5, half=.804), say(2.5, two=1.196), say(2.5, cur=2.99))[3].startswith("回帰の段の影響は"))
check("平均曲線との違いだけでも「決められない」", rr(say(2.5), say(2.5), say(2.5, cur=3.01))[3].startswith("決められない"))
print(f"\n{N[0]}/{N[1]}")
raise SystemExit(N[0] != N[1])
