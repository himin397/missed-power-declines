"""218・219・220 の試験（作り物のデータだけ。実データは読まない）。使い方：.venv/bin/python -I 実験/test_218_多くても何件か.py [3 つのコードのあるフォルダ]"""
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

import numpy as np
import pandas as pd

HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


K, C = load("m219", "219_答えを隠した低下.py"), load("m220", "220_多くても何件か.py")
A = K.A
C.A = A                                                            # 3 つのコードで同じ部品を使う
R = []


def ok(name, v):
    R.append((name, bool(v)))


def stops(f, *a):
    try:
        with redirect_stdout(io.StringIO()):
            f(*a)
    except SystemExit:
        return True
    return False


near_ = lambda a, b, t=1e-9: abs(a - b) <= t
REAL = dict(A.SITES)
# ---- 発電所の決まり
ok("窓：4 か所の数", [len(A.windows(s)) for s in ("Hill", "Pen", "Kel", "Ama")] == [9, 9, 15, 14])
ok("窓：初めと終わり", (A.windows("Hill")[0], A.windows("Hill")[-1], A.windows("Ama")[-1]) == ("2019-01", "2021-01", "2015-04"))
ok("風車：4 か所の数", [len(s["T"]) for s in REAL.values()] == [21, 14, 6, 60])
ok("低下の大きさに 3% が入り、主は 3%", .03 in A.DROPS and C.MAIN == .03 and K.DROP == .03)

# ---- 作り物の発電所（4 基・閾値を作る 2012〜2013 年・見張る 2014 年の初めから 12 か月）
TOY = {"T": ["a", "b", "c", "d"], "rated": 1000.0, "first": "2013-01-01", "design": ("2012-01", "2014-01"), "watch": ("2014-01", "2015-01"), "every": 1, "table": "toy.csv", "name": "toy", "folder": "", "key": "toy"}
A.SITES.clear()
A.SITES["toy"] = TOY
N = 730 * 144
rg = np.random.default_rng(1)
wind = np.clip(500 + 420 * np.sin(np.arange(N) / 300.0) + rg.normal(0, 60, N), 5, 1000)
P = np.clip(wind[:, None] * (1 + rg.normal(0, .01, (N, 4))), 5, 1000).astype(np.float32)
USE = np.ones((N, 4), bool)
USE[1000:1100, 0] = False                                          # 自分が使えない行
USE[3000:3050, 1:3] = False                                        # 相手の 2 基が抜けても、半分（2 基）は要る
DIR = np.full(N, 200.0)
DIR[5000:5010] = np.nan
tmp = tempfile.TemporaryDirectory()
D = os.path.join(tmp.name, "元")
A.write(D, "toy", P, USE, DIR)


class Line:
    """軽い代わりの見込み：相手の中央値に 1 つの係数を掛ける"""

    def __init__(self, x, y):
        self.c = float((x[:, -1] * y).sum() / (x[:, -1] ** 2).sum())

    def predict(self, x):
        return self.c * x[:, -1]


real_fit, A.M.fit = A.M.fit, Line
A.start(D)
ok("窓：見張る期間を越えない", A.windows("toy") == ["2014-01", "2014-04", "2014-07"])
A.M.G.update(ok=USE, power=P, dir=DIR, first=np.datetime64("2013-01", "M"), rated=1000.0)
b = A.plain(("toy", 0, "2014-04"))
e, n, _ = A.M.shift(0, [1, 2, 3], A.M.rows("2014-04", 6), A.M.rows("2013-04", 12))
ok("低下なしのずれが、見張りの道具と同じ", near_(b["e"], e, 1e-12) and b["n"] == n)
A.M.fit = real_fit
e, n, _ = A.M.shift(1, [0, 2, 3], A.M.rows("2014-01", 6), A.M.rows("2013-01", 12))
q = A.plain(("toy", 1, "2014-01"))
ok("本物の回帰でも、見張りの道具と同じ", near_(q["e"], e, 1e-12) and q["n"] == n)
A.M.fit = Line
t, x, y = A.used("toy", 0, "2014-01", "学ぶ")
ok("使う行：自分の使えない行・向きの無い行・相手が半分に足りない行を外す", not set(range(1000, 1100)) & set(t) and not set(range(5000, 5010)) & set(t) and not set(range(3000, 3050)) & set(t) and len(t) == 365 * 144 - 160)
ok("使う行：学ぶのは直前の 12 か月", t[0] == 0 and t[-1] == 365 * 144 - 1)
ok("使う行：比べるのは 6 か月", A.used("toy", 1, "2014-04", "比べる")[0][[0, -1]].tolist() == [A.row("toy", "2014-04-01"), A.row("toy", "2014-10-01") - 1])
v = np.array([100.0, 969.0, 970.0, 999.0])
ok("低下：定格の 97% より低い行だけ・始まりの行から", A.fall(v, np.arange(4), 0, 1000.0, .1).tolist() == [90.0, 872.1, 970.0, 999.0] and A.fall(v, np.arange(4), 1, 1000.0, .1)[0] == 100.0 and A.fall(v, np.arange(4), 1, 1000.0, .1)[1] < 969)
low = float(A.used("toy", 2, "2014-01", "比べる")[2][A.used("toy", 2, "2014-01", "比べる")[2] < 970].sum() / A.used("toy", 2, "2014-01", "比べる")[2].sum())
ok("s：定格より下の発電量の割合", near_(A.plain(("toy", 2, "2014-01"))["s"], low))

# ---- どの窓が関わるか
ok("窓：始まりの日が窓の初日なら、途中の扱い（学び直さない）", A.near("toy", "2014-04-01") == [("2014-01", "途中"), ("2014-04", "途中"), ("2014-07", "前")])
ok("窓：始まりの日が窓の頭の前日なら、学び直す", A.near("toy", "2014-03-31") == [("2014-01", "途中"), ("2014-04", "前"), ("2014-07", "前")])
ok("窓：窓の終わりの日は、その窓に入らない", A.near("toy", "2014-07-01") == [("2014-04", "途中"), ("2014-07", "途中")])
ok("窓：学ぶ期間の初日に始まる低下は見ない", A.near("toy", "2013-04-01") == [("2014-01", "前")] and A.near("toy", "2013-04-02") == [("2014-01", "前"), ("2014-04", "前")])

# ---- 学び直し
f0, f1 = A.expected("toy", 0, "2014-07"), A.expected("toy", 0, "2014-07", A.row("toy", "2014-01-01"), .03)
tl, xl, yl = A.used("toy", 0, "2014-07", "学ぶ")
y2 = np.where((tl >= A.row("toy", "2014-01-01")) & (yl < 970), yl * .97, yl)
ok("学び直し：学ぶ行にも低下を入れると、見込みが下がる", near_(f1 / f0, float((xl[:, -1] * y2).sum() / (xl[:, -1] * yl).sum()), 1e-12) and f1 < f0)
e0 = A.plain(("toy", 0, "2014-07"))
s1 = A.shifted("toy", 0, "2014-07", "前", "2014-01-01", .03, e0["見込み"])
full = (1 + e0["e"]) * (1 - .03 * e0["s"]) - 1
ok("学ぶ期間に混ざると、見えにくくなる（学び直した見込みの分だけ戻る）", near_(s1, (1 + full) * f0 / f1 - 1, 1e-12) and full < s1 < e0["e"] - .003)
s2 = A.shifted("toy", 0, "2014-07", "途中", "2014-07-01", .03, e0["見込み"])
ok("窓の初日からなら、低下の分だけずれる", near_(s2, (1 + e0["e"]) * (1 - .03 * e0["s"]) - 1, 1e-9))
s3 = A.shifted("toy", 0, "2014-07", "途中", "2014-10-01", .03, e0["見込み"])
ok("窓の途中からなら、後の行だけ下がる", s2 < s3 < e0["e"])
two = os.path.join(tmp.name, "自分だけ別")
A.write(two, "toy", P * np.array([.9, 1, 1, 1], np.float32), USE, DIR)
np.save(os.path.join(two, "toy", "own.npy"), P)
A.start(two)
ok("own があれば、自分の出力だけそちらを使う", (A.used("toy", 0, "2014-07", "比べる")[2] == P[A.used("toy", 0, "2014-07", "比べる")[0], 0]).all() and A.plain(("toy", 0, "2014-07"))["e"] == e0["e"] and np.nanmax(np.abs(A.used("toy", 1, "2014-07", "比べる")[1][:, 0] - .9 * P[A.used("toy", 1, "2014-07", "比べる")[0], 0])) < 1e-3)
A.start(D)

# ---- 拾えたかの数え方
base = {x: (A.plain(("toy", 0, x))["e"], A.plain(("toy", 0, x))["見込み"], .012) for x in A.windows("toy")}
w = pd.DataFrame(A.when(("toy", 0, [("2014-04-01", .1)], base)))
g = w[np.isclose(w["低下"], .05)]
ok("拾えたら、残りの窓は見ない", g["新しく"].tolist()[-1] and g["新しく"].sum() == 1 and len(g) < 3)
ok("低下の大きさごとに別々", set(w["低下"]) == set(A.DROPS))
hard = {x: (e, f, 9.0) for x, (e, f, _) in base.items()}
w = pd.DataFrame(A.when(("toy", 0, [("2014-04-01", .1)], hard)))
ok("拾えない時は、関わる窓を全部見る", len(w) == 3 * len(A.DROPS) and not w["新しく"].any())
rung = {x: (-.5 if x == "2014-04" else e, f, 9.0 if x != "2014-04" else .0001) for x, (e, f, _) in base.items()}
w = pd.DataFrame(A.when(("toy", 0, [("2014-04-01", .1)], rung)))
ok("元から鳴っていた窓は、拾えた数に入れない", w["元から"].sum() == len(A.DROPS) and not w["新しく"].any())
none = {x: ((np.nan, np.nan, .01) if x == "2014-01" else (e, f, .012)) for x, (e, f, _) in base.items()}
w = pd.DataFrame(A.when(("toy", 0, [("2014-04-01", .1)], none)))
ok("元のずれが無い窓は、鳴らない扱い", not w[w["x"] == "2014-01"]["新しく"].any() and w["新しく"].any())
lost = {x: ((np.nan, np.nan, .001) if x == "2014-07" else (e, f, 9.0)) for x, (e, f, _) in base.items()}
w = pd.DataFrame(A.when(("toy", 0, [("2014-04-01", .1)], lost)))
ok("元のずれが無い窓は、学び直す時も計算しない", w[w["x"] == "2014-07"]["e"].isna().all() and not w["新しく"].any())

# ---- くじの日
d = A.days("toy")
z = pd.DataFrame(d, columns=["i", "日", "年"])
ok("くじ：風車ごと・月ごとに 1 日", len(d) == 4 * 12 and z.groupby("i")["日"].apply(lambda v: sorted({x[:7] for x in v}) == [f"2014-{m:02d}" for m in range(1, 13)]).all())
ok("くじ：代表する長さの合計が、見張った期間", near_(z.groupby("i")["年"].sum().max(), 365 / 365.25) and near_(z.groupby("i")["年"].sum().min(), 365 / 365.25))
ok("くじ：何度引いても同じ・風車ごとに違う", d == A.days("toy") and z[z["i"] == 0]["日"].tolist() != z[z["i"] == 1]["日"].tolist())
TOY["every"] = 3
z3 = pd.DataFrame(A.days("toy"), columns=["i", "日", "年"])
ok("くじ：3 か月ごと", len(z3) == 16 and near_(z3["年"].sum(), 4 * 365 / 365.25) and {v[5:7] for v in z3["日"]} - {"01", "04", "07", "10"})
TOY["every"] = 1

# ---- 上限
ok("ポアソン：0 件なら 3.00・9 件なら 15.71", near_(C.same(0, [1.0]), 2.9957, 1e-4) and near_(C.same(9, [1.0]), 15.7052, 1e-4))
ok("ポアソン：見張れた年数で割る", near_(C.same(9, [2.0, 3.0]), C.same(9, [1.0]) / 5))
ok("ばらつく率：1 基で 0 件なら 19", near_(C.mixed(0, [1.0]), 19.0, 1e-9))
gx = np.random.default_rng(2)
S = np.array([.5, 1, 2, 3, 1, 1, 2, 2])
lam = C.mixed(4, S)
sim = gx.poisson(lam * S * gx.exponential(1, (400000, 8))).sum(1)
ok("ばらつく率：くじで作った数と合う", abs((sim <= 4).mean() - .05) < .002)
from scipy.stats import nbinom
lam = C.mixed(9, [2.5] * 40)
ok("ばらつく率：見張れた年数が全部同じなら、負の二項分布と同じ", near_(nbinom.cdf(9, 40, 1 / (1 + 2.5 * lam)), .05, 1e-9))
ok("点の値：警報 ÷ 見張れた年数", C.bound(3, [2.0, 4.0])["点の値（警報 ÷ 見張れた年数）"] == .5)
ok("ばらつく率：見張れていない風車は数に入らない", near_(C.mixed(2, [1.0, 2.0, 0.0]), C.mixed(2, [1.0, 2.0])))
ok("ばらつく率の方が、上限が大きい", C.bound(9, [1.0] * 100)["上限（1 基 1 年あたり）"] == C.mixed(9, [1.0] * 100) > C.same(9, [1.0] * 100))
ok("緩める：見張れた年数に掛ける", near_(C.bound(3, [2.0, 2.0], .5)["上限（1 基 1 年あたり）"], 2 * C.bound(3, [2.0, 2.0])["上限（1 基 1 年あたり）"], 1e-9) and C.bound(3, [2.0, 2.0], .5)["見張れた年数"] == 2)
ok("どこでも見張れていなければ、上限は出さない", C.bound(0, [0.0, 0.0])["上限（1 基 1 年あたり）"] is None)
ok("警報のまとめ：3 か月違いは 1 つ・6 か月違いは 2 つ・風車が違えば別", C.merge([(0, "2014-01"), (0, "2014-04"), (0, "2014-07")]) == 1 and C.merge([(0, "2014-01"), (0, "2014-07")]) == 2 and C.merge([(0, "2014-01"), (1, "2014-04")]) == 2 and C.merge([]) == 0)
ok("割合の上限：10 基で 0 件なら 25.9%", near_(C.share(0, 10), 1 - .05 ** .1, 1e-12) and C.share(3, 3) == 1.0 and C.share(0, 0) is None and near_(C.share(1, 10), .3942, 1e-4))

# ---- 見積もり 1 のまとめ
B = pd.DataFrame([{"site": "toy", "i": i, "x": x, "e": -.05 if (i, x) in ((1, "2014-01"), (1, "2014-04"), (2, "2014-07")) else 0.0} for i in range(4) for x in A.windows("toy")])
W = pd.DataFrame([{"site": "toy", "i": i, "日": f"2014-0{m}-05", "年": .5, "低下": drop, "x": x, "e": 0.0, "新しく": drop >= .03 and i < 2 and m == 1 and x == "2014-04"} for i in range(4) for m in (1, 7) for drop in A.DROPS for x in ("2014-01", "2014-04")])
F = C.fast(B, W, {"toy": pd.Series([.01] * 4)}, .5)
q = F["低下の大きさごと"]["3%"]
ok("見積もり 1：警報は、続く窓をまとめて 2", F["警報の数（まとめた後）"] == {"toy": 2})
ok("見積もり 1：見張れた年数は、拾えた日の長さの合計", q["4 か所（1 基だけが下がるとした時）"]["見張れた年数"] == 1.0 and F["見張った年数（風車 × 年）"]["toy"] == 4.0 and q["拾える割合"]["toy"] == .25)
ok("見積もり 1：主も、発電所ごとも、抜いた時も、比で緩める", q["4 か所"]["見張れた年数"] == .5 == q["発電所ごと"]["toy"]["見張れた年数"])
ok("見積もり 1：1 より大きい比では、厳しくしない", C.fast(B, W, {"toy": pd.Series([.01] * 4)}, 1.2)["低下の大きさごと"]["3%"]["4 か所"]["見張れた年数"] == 1.0)
ok("見積もり 1：点の値と、段階 17 の数え方", F["警報 ÷ 見張った年数"] == .5 and near_(F["同・段階 17 の数え方（鳴った窓の割合 × 年 4 回）"], 3 / 12 * 4))
ok("見積もり 1：値の無い窓があれば止まる", stops(C.fast, B.assign(e=np.nan), W, {"toy": pd.Series([.01] * 4)}, 1) and stops(C.fast, B, W.assign(e=np.nan), {"toy": pd.Series([.01] * 4)}, 1))
ok("見積もり 1：大きい低下ほど拾えるか", F["低下が大きいほど、どこでも拾える割合が下がらない"] is True)
W2 = W.assign(新しく=lambda v: v["新しく"] & (v["低下"] < .05))
ok("見積もり 1：崩れたら、そう出る", C.fast(B, W2, {"toy": pd.Series([.01] * 4)}, 1)["低下が大きいほど、どこでも拾える割合が下がらない"] is False)
ok("見積もり 1：くじの日の無い風車があれば止まる", stops(C.fast, B, W[W["i"] < 3], {"toy": pd.Series([.01] * 4)}, 1))
A.SITES["b"] = {**TOY, "T": ["p"]}
B2 = pd.concat([B, pd.DataFrame([{"site": "b", "i": 0, "x": x, "e": 0.0} for x in A.windows("b")])])
W3 = pd.concat([W, pd.DataFrame([{"site": "b", "i": 0, "日": "2014-01-05", "年": 1.0, "低下": drop, "x": "2014-01", "e": 0.0, "新しく": True} for drop in A.DROPS])])
F = C.fast(B2, W3, {"toy": pd.Series([.01] * 4), "b": pd.Series([.01])}, 1)["低下の大きさごと"]["3%"]
ok("見積もり 1：発電所ごと・1 か所ずつ抜く・合わせる", (F["4 か所"]["見張れた年数"], F["発電所ごと"]["b"]["見張れた年数"], F["1 か所ずつ抜いた"]["b"]["見張れた年数"], F["1 か所ずつ抜いた"]["b"]["警報"], F["発電所ごと"]["b"]["警報"]) == (2.0, 1.0, 1.0, 2, 0))
Q = pd.DataFrame([{"site": s, "i": i, "g": 3, "a": 1, "e": e, "閾値": -.02, "s": 1.0} for s, i, e in (("toy", 0, -.05), ("toy", 1, 0.0), ("b", 0, 0.0))])
F = C.slow(Q, 3)["低下の速さごと"]["年 1%"]
ok("見積もり 2：1 か所ずつ抜く", near_(F["1 か所ずつ抜いた上限（割合）"]["toy"], C.share(0, 1)) and near_(F["1 か所ずつ抜いた上限（割合）"]["b"], C.share(1, 2)) and near_(F["4 か所"]["上限（割合）"], C.share(1, 3)))
del A.SITES["b"]

# ---- 見積もり 2
Q = pd.DataFrame([{"site": "toy", "i": i, "g": g, "a": a, "e": e, "閾値": -.02, "s": .8} for i, g, a, e in ((0, 3, 1, -.05), (0, 3, 2, 0.0), (1, 3, 1, 0.0), (1, 3, 2, -.03), (2, 3, 1, 0.0), (2, 3, 2, .01), (3, 3, 2, .03), (0, 2, 9, -.05), (1, 2, 9, 0.0))])
F = C.slow(Q, 3)
ok("見積もり 2：1 基 1 回・いちばん新しい組", F["風車"]["toy"] == 4 and F["鳴った風車の名前"] == ["toy b"])
ok("見積もり 2：見張れている風車", {k: v["見張れている風車"]["toy"] for k, v in F["低下の速さごと"].items()} == {"年 0.5%": 1, "年 1%": 2, "年 1.6%": 3})
ok("見積もり 2：上限", near_(F["低下の速さごと"]["年 1%"]["4 か所"]["上限（割合）"], C.share(1, 2)) and near_(F["低下の速さごと"]["年 1.6%"]["発電所ごとの上限（割合）"]["toy"], C.share(1, 3)))
ok("見積もり 2：いちばん古い組・g＝2", C.slow(Q, 3, False)["鳴った風車の名前"] == ["toy a"] and C.slow(Q, 2)["鳴った風車の名前"] == ["toy a"] and C.slow(Q, 2)["風車"]["toy"] == 2)

# ---- 答えを隠した低下
many = [K.draw(s) for s in range(300)]
ok("くじ：低下の数は約 4 分の 1", abs(np.mean([len(v) for v in many]) / (4 * K.SETS) - .25) < .02 and K.SETS == 4)
ok("くじ：日は見張った期間の中", min(e["日"] for v in many for e in v) == "2014-01-01" and max(e["日"] for v in many for e in v) == "2014-12-31" and {e["組"] for v in many for e in v} == set(range(K.SETS)))
A.arrays = lambda site, raw: (P, USE, DIR)
A.limits = lambda site, raw: (pd.Series([.008] * 4), None)
K.draw = lambda seed: [{"組": 0, "site": "toy", "i": 2, "日": "2014-04-01"}, {"組": 1, "site": "toy", "i": 0, "日": "2014-12-30"}]
box, key = os.path.join(tmp.name, "問題"), os.path.join(tmp.name, "答え.json")
out = io.StringIO()
with redirect_stdout(out):
    K.make("", box, key)
ok("作る：画面には答えの指紋だけ", out.getvalue().strip() == "答えの指紋 " + K.digest(key))
p0, p1 = (np.load(os.path.join(box, k, "toy", "power.npy")) for k in ("0", "1"))
h = A.row("toy", "2014-04-01")
ok("作る：決めた風車の、決めた日から後だけが 3% 下がる", (p0[:h] == P[:h]).all() and (p0[:, [0, 1, 3]] == P[:, [0, 1, 3]]).all() and (p0[h:, 2] == np.where(P[h:, 2] < 970, P[h:, 2].astype(float) * .97, P[h:, 2])).all() and (p1[:, 2] == P[:, 2]).all())
ok("作る：答えを問題のフォルダに置こうとすると止まる・上書きしない", stops(K.make, "", os.path.join(tmp.name, "x"), os.path.join(tmp.name, "x", "答え.json")) and stops(K.make, "", box, os.path.join(tmp.name, "別.json")))
os.rename(key, key + ".隠した")                                    # 答えの無い状態で解けること
par = subprocess.run([sys.executable, "-I", os.path.join(HERE, "219_答えを隠した低下.py"), "並列", tmp.name], capture_output=True, text=True)
ok("並列：本物の並列の子に、関数とフォルダが渡る", par.returncode == 0 and par.stdout.strip() == "並列 [1, 2, 3] True")


def straight(f, jobs, folder):
    A.start(folder)
    return pd.DataFrame([x for j in jobs for v in [f(j)] for x in (v if isinstance(v, list) else [v])])


K.run = straight
ans = os.path.join(tmp.name, "解答.csv")
with redirect_stdout(io.StringIO()):
    K.solve("", box, ans)
os.rename(key + ".隠した", key)
S = pd.read_csv(ans, dtype={"x": str})
ok("解く：答えが無くても、全部の組・風車・窓を計算する", len(S) == K.SETS * 4 * 3 and set(S["組"]) == set(range(K.SETS)))
low = S.pivot_table(index="組", columns="i", values="e", aggfunc="min")
ok("解く：組ごとに、その組の配列を使う", low.loc[0, 2] < -.02 < -.01 < low.loc[1, 2] and low.loc[1, 2] == low.loc[2, 2] == low.loc[3, 2])
A.start(D)
B = pd.DataFrame([A.plain(("toy", i, x)) for i in range(4) for x in A.windows("toy")])
W = pd.DataFrame([{"site": "toy", "i": i, "日": f"2014-0{m}-05", "年": float(m), "低下": drop, "x": "2014-01", "新しく": drop > .02 and m == 3} for i in range(4) for m in (1, 3) for drop in A.DROPS])
ok("予想：日の長さで重みを付ける・3% の列を使う", K.rates(W, .03) == {"toy": .75} and K.rates(W, .02) == {"toy": 0.0})
events = json.load(open(key, encoding="utf-8"))
path, alone = K.both(events, "", box)
windows_ = {(n, x) for n, e in enumerate(events) for x, _ in A.near("toy", e["日"])}
ok("道の照合：関わる窓の全部で、解答と同じずれ", set(path) == set(alone) == windows_ and all(near_(path[n, x], float(S[(S["組"] == events[n]["組"]) & (S["i"] == events[n]["i"]) & (S["x"] == x)]["e"].iloc[0]), 1e-12) for n, x in path))
crowd = [{"組": 0, "site": "toy", "i": i, "日": "2014-03-10"} for i in (0, 1, 2)]
K.draw = lambda seed: crowd
with redirect_stdout(io.StringIO()):
    K.make("", os.path.join(tmp.name, "問題 2"), os.path.join(tmp.name, "答え 2.json"))
    K.solve("", os.path.join(tmp.name, "問題 2"), os.path.join(tmp.name, "解答 2.csv"))
S2 = pd.read_csv(os.path.join(tmp.name, "解答 2.csv"), dtype={"x": str})
p2, a2 = K.both(crowd, "", os.path.join(tmp.name, "問題 2"))
A.start(D)
V = K.open_(crowd, S2, B, W, p2, a2)
ok("1 基だけの時と分ける：相手が一緒に下がると、拾えなくなる", (V["1 基だけなら拾えた数"], V["拾えた数"]) == (3, V["拾えた数"]) and V["拾えた数"] < 3 and V["1 基だけなら拾えて、一緒だと拾えない"] == 3 - V["拾えた数"] and V["一緒だと拾えて、1 基だけなら拾えない"] == 0 and near_(V["比（拾えた ÷ 1 基だけなら拾えた）"], V["拾えた数"] / 3))
ok("1 基だけの時のずれは、元の配列で出したもの", all(a2[0, x] < p2[0, x] - .005 for x in ("2014-04",)))
V = K.open_(events, S, B, W, path, alone)
ok("開ける：拾えた低下と、拾えない低下（終わりの前日から）", [v["拾えた"] for v in V["一覧"]] == [True, False] and (V["低下の数"], V["拾えた数"], V["予想の数"]) == (2, 1, 1.5))
ok("開ける：差 −25 ポイントは「いいえ」・境目ではない", V["答え"] == "いいえ" and near_(V["差"], -.25) and V["境目"] is False)
ok("開ける：道の照合がずれていれば止まる・窓が欠けても止まる", stops(K.open_, events, S, B, W, {**path, (0, "2014-04"): path[0, "2014-04"] + 1e-6}, alone) and stops(K.open_, events, S, B, W, {k: v for k, v in path.items() if k != (0, "2014-04")}, alone) and stops(K.open_, events, S, B, W, path, {k: v for k, v in alone.items() if k != (0, "2014-04")}))
ok("開ける：低下を入れた風車は、「入れていない風車」に数えない", V["低下を入れていない風車で、新しく鳴った窓"] == 0 and V["低下を入れていない風車の窓"] == len(S) - 6)
ok("開ける：途中の窓に値が無ければ止まる", all(stops(K.open_, events, S, B, W, *(({**d, key_: np.nan} if d is which else d) for d in (path, alone))) for which in (path, alone) for key_ in list(path)[1:3]))
far, open2 = S.assign(警報=False), K.open_
K.open_ = lambda *a: open2(*a, path, alone)
ok("開ける：1 つも鳴らなければ 0", K.open_(events, far, B, W)["拾えた数"] == 0)
wrong = far.assign(警報=lambda v: (v["組"] == 0) & (v["i"] == 1))
ok("開ける：別の風車が鳴っても、拾えたとは数えない", K.open_(events, wrong, B, W)["拾えた数"] == 0 and K.open_(events, wrong, B, W)["低下を入れていない風車で、新しく鳴った窓"] == 3)
other = far.assign(警報=lambda v: (v["組"] == 1) & (v["i"] == 2))
ok("開ける：別の組で鳴っても、拾えたとは数えない", K.open_(events, other, B, W)["拾えた数"] == 0)
early = far.assign(警報=lambda v: (v["組"] == 1) & (v["i"] == 0) & (v["x"] == "2014-01"))
ok("開ける：関わりの無い窓が鳴っても、拾えたとは数えない", K.open_(events, early, B, W)["拾えた数"] == 0)
was = B.assign(e=lambda v: np.where((v["i"] == 2), -.5, v["e"]))
ok("開ける：元から鳴っていた窓は、拾えた数に入れない", K.open_(events, S, was, W)["拾えた数"] == 0)
ok("開ける：元は鳴っていて、鳴らなくなった窓", K.open_(events, far, was, W)["元は鳴っていて、鳴らなくなった窓"] == 3 * K.SETS)
ok("開ける：1 基だけの時も、元から鳴っていた窓は数えない", K.open_(events, S, was, W)["1 基だけなら拾えた数"] == 0)
K.open_ = lambda ev, *a: open2(ev, *a, {(n, x): path[0 if e["組"] == 0 else 1, x] for n, e in enumerate(ev) for x, _ in A.near("toy", e["日"])}, {(n, x): alone[0 if e["組"] == 0 else 1, x] for n, e in enumerate(ev) for x, _ in A.near("toy", e["日"])})
line = lambda got, n, r: K.open_([{"組": 0, "site": "toy", "i": 2, "日": "2014-04-01"}] * got + [{"組": 1, "site": "toy", "i": 0, "日": "2014-12-30"}] * (n - got), S, B, W.assign(新しく=lambda v: (v["低下"] > .02) & (v["日"].str[6] == "3"), 年=lambda v: np.where(v["日"].str[6] == "3", r, 1 - r)))
ok("線：−9 ポイントは「はい」で境目・−11 は「いいえ」で境目・−14 は境目でない・−5 は境目でない", [(v["答え"], v["境目"]) for v in (line(66, 100, .75), line(64, 100, .75), line(61, 100, .75), line(70, 100, .75))] == [("はい", True), ("いいえ", True), ("いいえ", False), ("はい", False)])
ok("線：上の側も同じ", [(v["答え"], v["境目"]) for v in (line(84, 100, .75), line(86, 100, .75), line(89, 100, .75))] == [("はい", True), ("いいえ", True), ("いいえ", False)])
K.open_ = open2
with open(os.path.join(tmp.name, "壊れ.json"), "w") as f:
    f.write("[]")
sys.argv = ["x", "開ける", "", box, tmp.name, key, "違う指紋", ans, K.digest(ans), os.path.join(tmp.name, "r.json")]
ok("開ける：答えの指紋が違えば止まる", stops(K.main) and not os.path.exists(os.path.join(tmp.name, "r.json")))
sys.argv[6:9] = [K.digest(key), ans, "違う"]
ok("開ける：解答の指紋が違えば止まる", stops(K.main) and not os.path.exists(os.path.join(tmp.name, "r.json")))
B.assign(x=B["x"]).to_csv(os.path.join(tmp.name, "元.csv"), index=False)
W.to_csv(os.path.join(tmp.name, "いつ.csv"), index=False)
sys.argv[6:9] = [K.digest(key), ans, K.digest(ans)]
ok("開ける：指紋が合えば出力する", not stops(K.main) and json.load(open(os.path.join(tmp.name, "r.json"), encoding="utf-8"))["拾えた数"] == 1)

# ---- 前の段階との照合
raw = os.path.join(tmp.name, "生")
os.makedirs(os.path.join(raw, "段階27"))
F = B.assign(e=lambda v: np.where((v["i"] == 1) & (v["x"] == "2014-01"), -.02, v["e"]))
count = lambda k: int(((1 + F["e"]) * (1 - k / 100 * F["s"]) - 1 < -.008).sum())
good = {"toy": {"1 基の急な低下": {"全部の行 → 定格より下だけ（警報の数）": {f"{k}%": [0, count(k)] for k in (0, 1, 2, 3, 5)}}}}


def wants(J, d):
    json.dump(J, open(os.path.join(raw, "段階27", "定格より下だけ_直し.json"), "w", encoding="utf-8"), ensure_ascii=False)
    A.limits = lambda site, raw: (pd.Series([.008] * 4), d)


prev = F[["i", "x", "e", "n"]].rename(columns={"n": "n_e"})
wants(good, prev)
ok("照合：同じなら通る", A.check(F, raw)["toy"]["0%"] == count(0) >= 1)
ok("照合：ずれが違えば止まる", stops(A.check, F.assign(e=F["e"] + 1e-6), raw))
ok("照合：行の数が違えば止まる", stops(A.check, F.assign(n=F["n"] + 1), raw))
ok("照合：組が欠けたら止まる", stops(A.check, F.iloc[1:], raw))
ok("照合：同じ組が 2 つあれば止まる（値が同じでも）", stops(A.check, pd.concat([F, F.iloc[[3]]]), raw) and (wants(good, pd.concat([prev, prev.iloc[[3]]])) or stops(A.check, F, raw)))
wants(good, prev)
ok("照合：1 行を削って別の行を写したら止まる", stops(A.check, pd.concat([F.iloc[1:], F.iloc[[3]]]), raw))
bad = json.loads(json.dumps(good))
bad["toy"]["1 基の急な低下"]["全部の行 → 定格より下だけ（警報の数）"]["3%"][1] += 1
wants(bad, prev)
ok("照合：警報の数が違えば止まる", stops(A.check, F, raw))

for name, v in R:
    print("通過" if v else "失敗", name)
print(f"\n{sum(v for _, v in R)}/{len(R)}")
raise SystemExit(not all(v for _, v in R))
