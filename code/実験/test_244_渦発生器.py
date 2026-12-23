"""243・244 の試験（作り物の zip。本物のデータは読まない）。使い方：.venv/bin/python -I 実験/test_244_渦発生器.py"""
import importlib.util
import os
import sys
import tempfile
import zipfile

HERE = os.environ.get("KODO", os.path.dirname(os.path.abspath(__file__)))
s = importlib.util.spec_from_file_location("m244", os.path.join(HERE, "244_渦発生器の数える単位.py"))
K = importlib.util.module_from_spec(s)
s.loader.exec_module(K)
import numpy as np
import pandas as pd

M, ok, ng = K.M, 0, []


def check(name, cond):
    global ok
    if cond:
        ok += 1
    else:
        ng.append(name)


def near(a, b, e=1e-12):
    return abs(a - b) < e


def fake(rng, days=70, cut=50, gain=0.0, slow=0.0):
    t = pd.date_range("2010-04-29 06:20", periods=days * 144, freq="10min")
    V = 6 + 3 * np.sin(np.arange(len(t)) / 300) + rng.normal(0, 0.5, len(t))
    D = rng.uniform(0, 360, len(t))
    c = np.clip(V / 14 + 0.05 * np.sin(np.deg2rad(D)), 0.01, 1)
    a = (np.arange(len(t)) >= cut * 144).astype(int)
    y = c * (1 + rng.normal(0, 0.02, len(t))) * (1 + gain * a)
    return pd.DataFrame({"": np.arange(1, len(t) + 1), "time": [f"{x.month}/{x.day}/{x.year} {x.hour}:{x.minute:02d}" for x in t], "upgrade status": a, "V": V, "D": D, "S": 0.1, "rho": 1.1, "I": 0.1, "VcosD": 0, "VsinD": 0, "y_test (normalized)": y, "y_ctrl (normalized)": c})


def put(d, name=M.VG):
    f = tempfile.mktemp(suffix=".zip")
    with zipfile.ZipFile(f, "w") as z:
        z.writestr(name, d.to_csv(index=False))
    return f


rng = np.random.default_rng(1)
raw = fake(rng, gain=0.03)
path = put(raw)
# 守り：開けないと決めた行
d = M.load(path, M.VG)
late = d["after"] == 1
check("印 1 の値は全部捨てる", d.loc[late, ["V", "D", "rho", "S", "I", "y", "c", "sin", "cos"]].isna().all().all())
check("印 0 の値は残る", d.loc[~late, ["V", "D", "rho", "S", "I", "y", "c", "sin", "cos"]].notna().all().all())
o = M.load(path, M.VG, open_after=True)
check("開けた時は残る", o[["y", "c", "sin"]].notna().all().all())
check("y は試す風車・c は対照", near(o["y"][3], round(raw["y_test (normalized)"][3], 6)) and near(o["c"][3], round(raw["y_ctrl (normalized)"][3], 6)))
check("6 桁に丸める", near(o["V"][5], round(raw["V"][5], 6)) and near(o["sin"][5], round(np.sin(np.deg2rad(round(raw["D"][5], 6))), 6), 2e-6))
check("日の番号は暦の日", o["day"][0] == 0 and o["day"][106] == 1 and o["day"][105] == 0)
for name, bad in (("時刻の重なり", pd.concat([raw[:5], raw[4:]])), ("順番の乱れ", raw.iloc[[1, 0, *range(2, 50)]])):
    try:
        M.load(put(bad), M.VG)
        check(name + "で止まる", False)
    except SystemExit:
        check(name + "で止まる", True)
# 見込み：自分のまとまりを学ばない
seen = []
real = M.expect
M.expect = lambda d, learn, look, cols: (seen.append((learn.copy(), look.copy())), np.zeros(look.sum()))[1]
b = (~late).to_numpy()
M.crossed(d, b, ["c"])
g = d["day"].to_numpy() // 5
check("学ぶ行と見る行が重ならない", all(not (x & y).any() for x, y in seen))
check("同じ 5 日を両方に入れない", all(not set(g[x]) & set(g[y]) for x, y in seen))
check("前の行を全部見込む", (sum(y.astype(int) for _, y in seen) == b).all())
check("学ぶのは前だけ", all(not (x & ~b).any() for x, _ in seen))
seen.clear()
K.expected(d, b, ~b, "対照と風向き")
check("後の見込みは、前の全部から", (seen[-1][0] == b).all() and (seen[-1][1] == ~b).all())
M.expect = real
# D と標準誤差：手で出した答え
y = np.array([1.0, 1, 2, 2, 1.2, 1.2, 2.2, 2.6])
f = np.array([1.0, 1, 2, 2, 1.0, 1.0, 2.0, 2.0])
day = np.array([0, 0, 13, 13, 14, 14, 27, 27])
B = np.arange(8) < 4
m = K.measure(y, f, day, B, ~B)
check("D", near(m["D"], 7.2 / 6 - 1))
u = (y[4:] - 1.2 * f[4:]) / 6 / 1.2
check("10 分の標準誤差", near(m["10 分"]["SE"], (4 / 3 * (u ** 2).sum()) ** 0.5 * 1.2))
w = np.array([u[:2].sum(), u[2:].sum()])
check("7 日の標準誤差", near(m["7 日"]["SE"], (2 * (w ** 2).sum()) ** 0.5 * 1.2))
check("単位の数", m["7 日"]["後の単位"] == 2 and m["10 分"]["後の単位"] == 4 and m["1 日"]["後の単位"] == 2)
check("14 日は単位 1 つ → 値なし", m["14 日"]["SE"] is None and m["14 日"]["p"] is None)
y0 = np.array([0.9, 1.1, 2.1, 1.7, 1.2, 1.2, 2.2, 2.6])
m0 = K.measure(y0, f, day, B, ~B)
v0 = (y0[:4] - 5.8 / 6 * f[:4]) / 6 / (5.8 / 6)
check("前の側のばらつきも足す", near(m0["10 分"]["SE"], (4 / 3 * (u ** 2).sum() + 4 / 3 * (v0 ** 2).sum()) ** 0.5 * 1.2 / (5.8 / 6)))
check("D は前の比で割る", near(m0["D"], 1.2 / (5.8 / 6) - 1))
check("p は上がる側・自由度は後の単位 − 1", near(m0["10 分"]["p"], K.stats.t.sf(m0["D"] / m0["10 分"]["SE"], 3)) and m0["10 分"]["p"] < 0.5)
# 判定
t95 = K.stats.t.ppf(0.95, 8)
P = lambda z: float(K.stats.t.sf(z, 8))
def made(z7, p10, D=0.02):
    return {"D": D, "7 日": {"z": z7, "SE": 0.01, "後の単位": 9, "p": P(z7)}, "10 分": {"p": p10}}
check("判定 1 は 7 日の p", K.judge(made(t95 + 0.01, 0.2))["判定 1"]["答え"] == "はい" and K.judge(made(t95 - 0.01, 0.2))["判定 1"]["答え"] == "いいえ")
check("厳しい側は 1.25 で割った z", K.judge(made(1.25 * t95 + 0.01, 0.2))["厳しい側"]["答え"] == "はい" and K.judge(made(1.25 * t95 - 0.01, 0.2))["厳しい側"]["答え"] == "いいえ")
check("境目", K.judge(made(t95, 0.2))["判定 1"]["境目"] and not K.judge(made(9, 0.2))["判定 1"]["境目"] and not K.judge(made(0, 0.2))["判定 1"]["境目"])
check("判定 2 は 10 分の p", K.judge(made(0, 0.049))["判定 2"]["答え"] == "はい" and K.judge(made(9, 0.051))["判定 2"]["答え"] == "いいえ")
q = K.judge(made(2, 0.2))["90% の幅"]
check("90% の幅", near(q[1] - 0.02, t95 * 0.01) and near(q[0] + q[1], 0.04))
check("半端な日は最後のまとまりへ", list(K.blocks(np.array([5, 11, 12, 18, 19]), 7)) == [0, 0, 1, 1, 1] and K.blocks(np.arange(57), 7).max() == 7 and K.blocks(np.arange(56), 7).max() == 7 and K.blocks(np.arange(57), 1).max() == 56 and K.blocks(np.arange(3), 7).max() == 0)
e = pd.DataFrame({"V": [5.2] * 40 + [9.5] * 3 + [5.9] * 3 + [9.1], "y": [1.0] * 43 + [0.49, 0.5, 1.0, 0.1], "c": [2.0] * 45 + [0.9, 0.1]})
check("止まっていた行：前の中央値の半分・2 基とも・行の少ない風速では外さない", list(K.running(e, np.arange(47) < 43)) == [True] * 43 + [False, True, False, True])
check("主の決まり", (K.MAIN, K.UNIT, K.CALM, K.LINE, K.EDGE) == ("対照と風向き", "7 日", 1.25, 0.05, (0.03, 0.10)))
check("気象塔だけの見込みに、対照の出力は入らない", "c" not in M.INPUTS["気象塔だけ"] and "c" in M.INPUTS["対照と風向き"] and all("y" not in v for v in M.INPUTS.values()))
# 通し：入れた 3% が戻る・静かな時は 0 の近く・別の 1 基の計算
out = tempfile.mktemp(suffix=".json")
sys.stdout, keep = open(os.devnull, "w"), sys.stdout
K.final(path, out, M.VG)
sys.stdout = keep
J = K.json.load(open(out, encoding="utf-8"))
check("入れた 3% が戻る", abs(J["対照と風向き・全部"]["D"] - 0.03) < 0.004)
check("対照の 1 基は動かない", abs(J["対照の 1 基・気象塔だけ"]["D"]) < 0.01)
check("14 日・35 日の範囲", J["対照と風向き・はじめの 14 日"]["1 日"]["後の単位"] == 14 and J["対照と風向き・全部"]["1 日"]["後の単位"] in (20, 21))
check("判定は主の見込みから", J["判定"] == K.judge(J["対照と風向き・全部"]) and J["補助：対照と気象塔での同じ判定"] == K.judge(J["対照と気象塔・全部"]))
hole = raw.copy()
hole.loc[7100, "y_test (normalized)"] = np.nan
try:
    sys.stdout = open(os.devnull, "w")
    K.final(put(hole), out, M.VG)
    done = True
except SystemExit:
    done = False
sys.stdout = keep
check("値の無い行で止まる", not done)
x = K.quiet((path, M.VG, 14, "対照と風向き", False))
check("行の足りない偽の境目は出さない", x is None)
# 回帰を外して（見込み＝対照の出力）、範囲だけを見る
real2, K.expected = K.expected, lambda d, before, after, way: d["c"].to_numpy()
far = put(fake(rng, days=170, cut=160))
x = K.quiet((far, M.VG, 42, "対照と風向き", False))
check("偽の後は 56 日", x["1 日"]["後の単位"] == 56 and x["7 日"]["後の単位"] == 8)
check("前後 7 日は学ばない", x["1 日"]["前の単位"] == 161 - 56 - 14)
x = K.quiet((far, M.VG, 98, "対照と風向き", True))
check("前だけで学ぶ", x["1 日"]["前の単位"] == 91)
grow = fake(rng, days=100, cut=40)
grow.loc[grow.index >= 80 * 144, "y_test (normalized)"] *= 1.2                    # 36 日目より後だけ大きく動く
sys.stdout = open(os.devnull, "w")
K.final(put(grow), out, M.VG)
sys.stdout = keep
J = K.json.load(open(out, encoding="utf-8"))
stop = fake(rng, days=100, cut=40)
stop.loc[(stop.index >= 60 * 144) & (stop.index < 62 * 144), "y_test (normalized)"] = 0.0      # 後の中で 2 日止まる
sys.stdout, o3 = open(os.devnull, "w"), tempfile.mktemp()
K.final(put(stop), o3, M.VG)
sys.stdout = keep
S = K.json.load(open(o3, encoding="utf-8"))
check("止まっていた行を外して数える", S["外した行"] == {"前": 0, "後": 288} and S["止まっていた行を外す"]["10 分"]["後の単位"] == 60 * 144 - 288 and S["止まっていた行を外す"]["D"] - S["対照と風向き・全部"]["D"] > 0.01)
check("止まっていた行の判定", J["補助：止まっていた行を外した同じ判定"] == K.judge(J["止まっていた行を外す"]) and J["外した行"]["後"] >= 0)
def verdict(first="はい", edge=False, wide="はい", mast="はい", up="はい", moved=False):
    """final の最後の条件だけを、作った答えで通す"""
    yes = lambda a, b=False: {"p": 0, "答え": a, "境目": b}
    seq = iter([{"判定 1": yes(first, edge), "厳しい側": yes(wide), "判定 2": yes("はい")}, {"判定 1": yes(mast)}, {"判定 1": yes(up)}])
    keepj, keepc, K.judge = K.judge, K.control, lambda m: next(seq)
    K.control = lambda *a: {"7 日": {"p": 0.001 if moved else 0.4}}
    sys.stdout, o2 = open(os.devnull, "w"), tempfile.mktemp()
    try:
        K.final(path, o2, M.VG)
    finally:
        sys.stdout, K.judge, K.control = keep, keepj, keepc
    return K.json.load(open(o2, encoding="utf-8"))["はっきり見えた"]
check("はっきり見えた：全部そろった時だけ", verdict() and not any((verdict(first="いいえ"), verdict(edge=True), verdict(wide="いいえ"), verdict(mast="いいえ"), verdict(up="いいえ"), verdict(moved=True))))
check("判定は、後の全部の日で", J["判定"] == K.judge(J["対照と風向き・全部"]) and J["判定"] != K.judge(J["対照と風向き・はじめの 35 日"]))
K.expected = real2
keep3, M.change = M.change, lambda d, before, after, cols: (float(after.sum() + before.sum() / 1e6), None)
x = M.false_start((far, M.VG, 42, "対照と風向き", False))
check("243 の偽の後も 56 日・前後 7 日", abs(x["変化"] - x["後の行"] - x["前の行"] / 1e6) < 1e-6 and x["後の行"] == 56 * 144 and x["前の行"] == 90 * 144)
M.change = keep3
print(f"試験 {ok}/{ok + len(ng)}", ng)
sys.exit(bool(ng))
