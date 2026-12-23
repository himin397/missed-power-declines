"""112 の試験（作り物のデータ）。使い方：.venv/bin/python -I 実験/test_112_事後の確かめ.py"""
import importlib.util
import os
import tempfile

os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m112", os.path.join(HERE, "112_洋上60基の事後の確かめ.py"))
K = importlib.util.module_from_spec(s)
s.loader.exec_module(K)
J, T, D64, n_ = K.J, K.T, np.datetime64, [0, 0]
POS = os.path.join(os.path.dirname(HERE), "参考", "段階27_PrincessAmalia", "位置と開け具合.csv")


def check(name, ok):
    n_[0] += bool(ok)
    n_[1] += 1
    print("○" if ok else "×", name, flush=True)


p = pd.read_csv(POS)
x, y = p["easting"].to_numpy(float), p["northing"].to_numpy(float)
check("開け具合：配列で書き直したものが、106 の表と同じ（60 基）", np.allclose(K.open_share(x, y, 170), p["open"], atol=.001))
check("開け具合：2 基だけなら、相手のいる向きの ±15 度だけがふさがる（東に 800 m）", np.allclose(K.open_share(np.array([0., 800.]), np.array([0., 0.]), 35), [(110 - 31) / 110, 1], atol=.01) and np.allclose(K.open_share(np.array([0., 1700.]), np.array([0., 0.]), 35), [1, 1]))

rg = np.random.default_rng(5)
a = pd.DataFrame([{"x": str(D64("2010-01", "M") + k), "turbine": t, "e": rg.standard_t(3) * .006, "n": 1} for k in range(64) for t in T])
a.loc[rg.random(len(a)) < .02, "e"] = np.nan
b = pd.DataFrame([{"b": str(D64("2009-01", "M") + k), "g": g, "turbine": t, "e": rg.standard_t(3) * .006 * np.sqrt(g), "n": 1} for g in range(1, 6) for k in range(0, 81 - 12 * (g + 1) + 1, 3) for t in T])
b.loc[rg.random(len(b)) < .02, "e"] = np.nan
w = [str(D64("2009-01", "M") + k) for k in (0, 6, 12)]
t_ = (np.arange(110) + .5) * 10 / 365.25
o = p.set_index("turbine")["open"].reindex(T).to_numpy()
c = pd.DataFrame([{"b": q, "turbine": t, "まとまり": k, "n": 450, "E": v} for q in w for j, t in enumerate(T) for k, v in enumerate(-.02 * o[j] * t_ + rg.normal(0, .002, 110))])
with tempfile.TemporaryDirectory() as d:
    for n, v in (("急", a), ("ゆっくり", b), ("並び_主", c)):
        v.to_csv(os.path.join(d, n + ".csv"), index=False)
    R = K.checks(d, POS)
m1, m2 = J.a1(a), J.a2(b)
check(f"数え直し：A1 の警報の数が、110 と同じ（{R['1. 数え直し']['A1 の警報（低下ごと）']}）", {k: v[0] for k, v in m1["警報"].items()} == R["1. 数え直し"]["A1 の警報（低下ごと）"] and m1["判定した数"] == R["1. 数え直し"]["A1 の判定した数"] and m1["警報"]["0%"][0] > 0)
check("数え直し：A2 の g ごとの警報の数が、110 と同じ", {g: [v["年 0%"][0], v["年 1%"][0], v["年 0%"][1]] for g, v in m2["g ごと"].items()} == R["1. 数え直し"]["A2 の g ごと［低下なし・年 1%・数］"])
check("誤報の固まり：時期ごとと風車ごとの合計が、誤報の数と同じ", sum(R["2. A1 の誤報の固まり"]["時期ごと"].values()) == sum(R["2. A1 の誤報の固まり"]["風車ごと"].values()) == m1["警報"]["0%"][0])
q = R["3. 向きを回した時の順位の相関（始まりの角度ごと）"]
check(f"向きを回す：170〜280 度の開け具合だけに従う作り物では、決めた向きが一番小さい（{q['決めた向き（170〜280 度）']}・{q['一番小さい']}）", q["36 通りのうち、決めた向きと同じか小さいもの"] == 1 and q["決めた向き（170〜280 度）"] < -.5 and len(q["全部"]) == 36)
q = R["4. C の相関の、別の数え方"]
check("別の数え方：窓ごと・段差を除かない時・段差の無い風車だけも負", all(v < -.3 for v in q["窓ごと"].values()) and q["段差を除かない傾き"] < -.5 and q["段差の無かった風車だけ"][0] < -.5)
print(f"\n{n_[0]}/{n_[1]}")
raise SystemExit(n_[0] != n_[1])
