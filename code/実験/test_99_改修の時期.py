"""99 の試験。使い方：.venv/bin/python -I 実験/test_99_改修の時期.py"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m99", os.path.join(HERE, "99_改修の時期を当てる.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
N = [0, 0]
D64 = np.datetime64


def check(name, ok):
    N[0] += bool(ok)
    N[1] += 1
    print("○" if ok else "×", name)


# --- 1. 境の探し方
E, n = np.r_[np.zeros(20), np.full(20, -.04)], np.full(40, 500)
b = M.best(E, n, "2020-01-01")
check("段差の場所と大きさが戻る（20 個目の後・−4%）", b[2] == b[3] == D64("2020-01-01") + 200 and np.isclose(b[1], -.04))
F = E.copy()
F[18:23] = np.nan
b = M.best(F, n, "2020-01-01")
check("値の無いまとまりがあれば、境は幅を持つ（前の終わり〜後の始まり）", b[2] == D64("2020-01-01") + 180 and b[3] == D64("2020-01-01") + 230)
F = np.zeros(40)
F[:3] = .5
b = M.best(F, n, "2020-01-01")
check("両端 60 日は候補にしない", all(u >= D64("2020-01-01") + 60 and v <= D64("2020-01-01") + 340 for _, _, u, v in M.splits(F, "2020-01-01")) and b[2] >= D64("2020-01-01") + 60)
w = n.copy()
w[30] = 1
F = E.copy()
F[30] = 5.0
check("行の少ないまとまりの外れには引きずられにくい", M.best(F, w, "2020-01-01")[2] == D64("2020-01-01") + 200)
check("値が足りなければ None", M.best(np.full(40, np.nan), n, "2020-01-01") is None)

# --- 2. 当たりと偶然
check("当たり：15 日前と 15 日後はちょうど入る・16 日は外れ", M.hit(D64("2022-07-01"), D64("2022-07-05"), "2022-07-20", "2022-07-30") and M.hit(D64("2022-08-14"), D64("2022-08-20"), "2022-07-20", "2022-07-30") and not M.hit(D64("2022-07-01"), D64("2022-07-04"), "2022-07-20", "2022-07-30") and not M.hit(D64("2022-08-15"), D64("2022-08-20"), "2022-07-20", "2022-07-30"))
check("偶然の確率：二項分布と同じ（0.5 を 3 回）", np.allclose(M.luck([.5] * 3), [1, .875, .5, .125]))
check("主の 12 基は、日付の表で作業が 7 週間以内の風車の全部（T13 を除く）", {t for t, v in ((M.A.M69.M63.M59.H.T[i], v) for i, v in M.A.M69.M63.M59.works().items()) if (D64(v[1]) - D64(v[0])).astype(int) <= 49 and t != "T13"} == set(M.SHORT))

# --- 3. 通し：作り物の風と出力（6 基）で、3 つの信号
rg = np.random.default_rng(7)
h = M.A.M69.suitei("HillOfTowie")
M.WINDOWS = {"改修": ("2016-03-01", "2017-06-01"), "変化なし": ("2016-03-01", "2017-06-01")}
days = 520
n = 144 * days
w0 = np.abs(np.convolve(rg.normal(0, 1, n + 143), np.ones(144) / 12, "valid")) * 4 + 4
true = w0[:, None] * rg.uniform(.95, 1.05, 6) * (1 + rg.normal(0, .05, (n, 6)))
rho = np.repeat(1.22 + .04 * np.cos(np.arange(n // 6) / 8766 * 2 * np.pi), 6)
power = np.clip(2300 * rho[:, None] / 1.22 * (true / 12) ** 3, 0, 2300)
wind = true * (1 + rg.normal(0, .02, (n, 6)))
cut = h.slot(D64("2016-10-18"))
wind2, power2 = wind.copy(), power.copy()
wind2[cut:, 2] *= 1.03                                                    # T03：風速計の読みだけ +3%
power2[cut:, 4] *= .96                                                    # T05：出力だけ −4%
M.put(h, {"ok": np.ones((n, 6), bool), "wind": wind2, "power": power2}, rg.uniform(0, 360, n), rho)
got = {}
for kind in "ABC":
    for i in (0, 2, 4):
        x = pd.DataFrame(M.blocks((kind, "改修", i)))
        got[kind, i] = M.best(x["E"], x["n"], x["始まり"].iloc[0])
near = lambda q: abs((q[2] - D64("2016-10-18")).astype(int)) <= 10
check(f"A：読みが 3% 上がった風車は、その日に大きなマイナスの段差（{got['A', 2][1] * 100:.1f}%・{got['A', 2][2]}）", near(got["A", 2]) and got["A", 2][1] < -.04)
check(f"A：出力が 4% 下がった風車も、その日に約 −4%（{got['A', 4][1] * 100:.1f}%）", near(got["A", 4]) and abs(got["A", 4][1] + .04) < .005)
check(f"C：読みの変化だけに出る（T03 {got['C', 2][1] * 100:.1f}%・T05 {got['C', 4][1] * 100:.2f}%）", near(got["C", 2]) and abs(got["C", 2][1] - .03) < .01 and abs(got["C", 4][1]) < .01)
check(f"B：出力の変化だけに出る（T05 {got['B', 4][1] * 100:.1f}%・T03 {got['B', 2][1] * 100:.2f}%）", near(got["B", 4]) and abs(got["B", 4][1] + .04) < .01 and abs(got["B", 2][1]) < .01)
check(f"変わっていない風車の段差は小さい（A {got['A', 0][1] * 100:.2f}%）", abs(got["A", 0][1]) < .005)

# --- 4. 判定の通し
works = {t: ("2022-07-20", "2022-07-30") for t in (*M.SHORT, "T13")}


def made(right, size=-.05):
    rows = []
    for kind in "ABC":
        for name, start in (("改修", "2021-10-01"), ("変化なし", "2018-10-01")):
            for j, t in enumerate((*M.SHORT, "T13")):
                at = 30 if j < right else 50                                # 2022-07-28 か 2023-02-13
                for k in range(64):
                    e = (size if name == "改修" and t != "T13" and k >= at else 0) + (.001 if t == "T13" and name == "改修" else .004) * np.sin(k * 1.7 + j)
                    rows.append({"信号": kind, "窓": name, "turbine": t, "まとまり": k, "始まり": str(D64(start) + 10 * k), "n": 400, "E": e})
    return pd.DataFrame(rows)


r = M.judge(made(9), works)
check("9 基当たり → 「当てられた」・12 基とも線を超え、マイナス・対照の T13 は線の内側", r["判定"]["時期を当てられた（A・9 基以上・偶然 1% より小さい）"] and r["A"]["1. 当たり（12 基）"] == [9, 12] and r["A"]["2. 線を超えた・マイナスの向き（12 基）"] == [12, 12] and not r["A"]["3. T13（対照）"]["線を超えた"])
check("8 基なら「当てられた」にしない", not M.judge(made(8), works)["判定"]["時期を当てられた（A・9 基以上・偶然 1% より小さい）"])

print(f"\n{N[0]}/{N[1]}")
raise SystemExit(N[0] != N[1])
