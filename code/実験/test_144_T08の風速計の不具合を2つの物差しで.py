"""144 の試験（手で作った値で、F の決め方・重なりの日数・判定の境目を確かめる）。
使い方：.venv/bin/python -I 実験/test_144_T08の風速計の不具合を2つの物差しで.py
"""
import datetime as dt
import importlib.util
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m144", os.path.join(HERE, "144_T08の風速計の不具合を2つの物差しで.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)

ok = fail = 0


def t(name, cond):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print("失敗:", name)


def wk(i):
    return (dt.date(2021, 1, 4) + dt.timedelta(days=7 * i)).isoformat()


# 1. 連なり：値の無い週 1 つは飛ばしてつなぐ・2 つで切る・外れた週で切る
dw = {wk(0): 0.1, wk(1): 0.1, wk(2): 0.1, wk(4): 0.1, wk(5): 0.1, wk(6): 0.0, wk(7): 0.1, wk(10): 0.1}
r = M.runs(dw, +1)
t("1 週の欠けはつなぐ", r[0] == (wk(0), wk(5), 5))
t("外れた週で切る", r[1] == (wk(7), wk(7), 1))
t("2 週の欠けで切る", r[2] == (wk(10), wk(10), 1) and len(r) == 3)
t("線ちょうどは当たらない", M.runs({wk(0): 0.08}, +1) == [])
t("負の向き", M.runs({wk(0): -0.09, wk(1): -0.2}, -1) == [(wk(0), wk(1), 2)])

# 2. F：8 週未満なら止まる・一番長い連なりを選ぶ・最後の週の日曜まで
try:
    M.fault_period({wk(i): 0.1 for i in range(7)})
    t("7 週で止まる", False)
except RuntimeError:
    t("7 週で止まる", True)
dwF = {**{wk(i): 0.1 for i in range(10)}, wk(10): 0.0, **{wk(i): 0.1 for i in range(11, 14)}}
F, best, allr = M.fault_period(dwF)
t("F は長い方", best == (wk(0), wk(9), 10))
t("F の終わりは日曜", F[1] == dt.date.fromisoformat(wk(9)) + dt.timedelta(days=6) and F[1].weekday() == 6)
try:
    M.fault_period({**{wk(i): 0.1 for i in range(8)}, wk(8): 0.0, **{wk(i): 0.1 for i in range(9, 17)}})
    t("同じ長さが 2 つで止まる", False)
except RuntimeError:
    t("同じ長さが 2 つで止まる", True)

# 3. 窓と重なりの日数（手計算）
w = M.month_window("2021-07", 12)
t("12 か月の窓", w == (dt.date(2021, 7, 1), dt.date(2022, 6, 30)))
Fx = (dt.date(2021, 11, 22), dt.date(2022, 6, 5))
t("重なり（2021-11-22〜2022-06-05＝196 日）", M.overlap_days(w, Fx) == 196)
t("重ならない", M.overlap_days(M.month_window("2020-01", 12), Fx) == 0)
t("3 か月の窓", M.month_window("2022-04", 3) == (dt.date(2022, 4, 1), dt.date(2022, 6, 30)))
t("1 日だけ重なる", M.overlap_days((dt.date(2022, 6, 5), dt.date(2022, 6, 30)), Fx) == 1)

# 4. 自分の風速計の物差し：判定 1 の窓の選び方・e ≤ −5% の境目・順位
names = ["T01", "T02", "T08"]


def d22(rows):
    out = []
    for b, a, es in rows:
        for tn, e in zip(names, es):
            out.append({"物差し": "自分", "名前": "g1", "b": b, "a": a, "turbine": tn, "実際": 100 * (1 + e), "見込み": 100.0})
    return pd.DataFrame(out)


D = d22([("2020-07", "2021-07", [0.0, 0.01, -0.05]),      # 後の窓が F と 196 日・ちょうど −5%
         ("2019-07", "2020-07", [0.0, -0.06, 0.0]),       # F と重ならない・ほかの風車の −6%
         ("2021-07", "2022-07", [0.0, 0.0, 0.2])])        # 基準が F と重なる
rows, j1, base_rows, other_big = M.own_ruler(D, Fx)
t("判定 1 の窓は 1 つ", len(j1) == 1 and j1[0]["a"] == "2021-07")
t("−5% ちょうどは e ≤ −5%", abs(j1[0]["T08のe"] + 0.05) < 1e-9 and j1[0]["順位（低い方から）"] == 1)
t("基準が重なる窓は記述へ", len(base_rows) == 1 and base_rows[0]["b"] == "2021-07")
t("ほかの大きな低下を拾う", [x[0] for x in other_big] == ["T02"])
J = M.judge(j1, other_big, [], {}, None)
t("判定 1 はい", J["判定1"] is True)
t("判定 3 いいえ（T02 の −6%）", J["判定3"] is False)
t("判定 2 は窓が無ければ決めない", J["判定2"] is None)

# 5. 順位が 1 でなければ判定 1 はいいえ（同じ値の時は低い方が無いので 1 位）
D2 = d22([("2020-07", "2021-07", [-0.07, 0.0, -0.06])])
_, j1b, _, ob = M.own_ruler(D2, Fx)
t("一番低くなければいいえ", M.judge(j1b, ob, [], {}, None)["判定1"] is False)
D3 = d22([("2020-07", "2021-07", [-0.06, 0.0, -0.06])])
_, j1c, _, _ = M.own_ruler(D3, Fx)
t("同じ値なら順位 1", j1c[0]["順位（低い方から）"] == 1)

# 6. ほかの風車と比べる物差し：閾値ちょうどは警報にしない・重なりの割合
thr = {3: {"風車ごと": (pd.Series({"T08": 0.01}), None, "")}, 6: {"風車ごと": (pd.Series({"T08": 0.01}), None, "")}}
c = pd.DataFrame([{"turbine": "T08", "k": 0.0, "W": 3, "cut": "2022-01", "e": -0.01},
                  {"turbine": "T08", "k": 0.0, "W": 3, "cut": "2021-10", "e": -0.5},
                  {"turbine": "T08", "k": 0.0, "W": 6, "cut": "2022-01", "e": -0.0100001},
                  {"turbine": "T08", "k": -0.01, "W": 6, "cut": "2022-01", "e": -0.9}])
nb = M.neighbor_ruler(c, thr, Fx)
t("k≠0 の行は使わない", len(nb) == 3)
by = {(r["W"], r["cut"]): r for r in nb}
t("閾値ちょうどは警報でない", by[(3, "2022-01")]["警報"] is False and by[(3, "2022-01")]["判定に使う"])
t("2021-10 の 3 か月は 43% で使わない", by[(3, "2021-10")]["判定に使う"] is False and abs(by[(3, "2021-10")]["Fに入る割合"] - 0.435) < 0.001)
t("閾値を少し越えれば警報", by[(6, "2022-01")]["警報"] is True)
t("判定 2 いいえ", M.judge([], [], nb, {}, None)["判定2"] is False)

# 7. 判定 4：|d| の連なりで数える。T08 の F を含む |d| の連なりは除く
allr = {"T08": {"abs": []}, "T01": {"abs": [(wk(5), wk(8), 4)]}}          # T08 の abs は F を抜いた後（main と同じ）
t("判定 4 いいえ（T01 の 4 週）", M.judge([], [], [], allr, (wk(0), wk(9), 10))["判定4"] is False)
allr["T01"]["abs"] = [(wk(5), wk(7), 3)]
t("判定 4 はい（3 週は数えない）", M.judge([], [], [], allr, (wk(0), wk(9), 10))["判定4"] is True)
# Codex round-47 の例：符号が交互の 4 週は |d| では 1 つの 4 週の連なり（符号別では 1 週ずつ）
alt = {wk(0): 0.09, wk(1): -0.09, wk(2): 0.09, wk(3): -0.09}
t("交互の符号は |d| で 4 週", M.runs(alt, 0) == [(wk(0), wk(3), 4)])
t("符号別では 1 週ずつ", M.runs(alt, +1) == [(wk(0), wk(0), 1), (wk(2), wk(2), 1)])
allr2 = {"T08": {"abs": [(wk(10), wk(19), 10)]}, "T01": {"abs": M.runs(alt, 0)}}
t("交互の 4 週で判定 4 いいえ", M.judge([], [], [], allr2, (wk(10), wk(19), 10))["判定4"] is False)
# 【直し 2026-12-19・Codex round-48 の重大】F を含む連なりを丸ごと除かない。F の週を抜いてから T08 の |d| の連なりを作る
dw8 = {**{wk(i): 0.10 for i in range(8)}, **{wk(i): -0.10 for i in range(8, 12)}}      # Codex の例：+0.10 を 8 週の直後に −0.10 を 4 週
F8, run8, _ = M.fault_period(dw8)
t("F は最初の 8 週", run8 == (wk(0), wk(7), 8))
t("|d| では 12 週の 1 つの連なり（直す前はこれを丸ごと除いていた）", M.runs(dw8, 0) == [(wk(0), wk(11), 12)])
rest = M.runs(M.without_f(dw8, run8), 0)
t("F を抜くと F の外の 4 週が残る", rest == [(wk(8), wk(11), 4)])
t("F の外の 4 週で判定 4 いいえ", M.judge([], [], [], {"T08": {"abs": rest}}, run8)["判定4"] is False)
dw9 = {**{wk(i): 0.10 for i in range(8)}, **{wk(i): -0.10 for i in range(8, 11)}, wk(11): 0.0}   # F の外は 3 週だけ
t("F の外が 3 週なら判定 4 はい", M.judge([], [], [], {"T08": {"abs": M.runs(M.without_f(dw9, run8), 0)}}, run8)["判定4"] is True)
dw10 = {**{wk(i): 0.10 for i in range(8)}, wk(9): 0.10, wk(10): 0.10, wk(11): 0.10, wk(12): 0.10}   # F の後に 1 週あけて 4 週
r10 = M.fault_period(dw10)[1]
t("1 週あけて続く連なりは F に入る（F が 12 当たり）", r10 == (wk(0), wk(12), 12))
t("F の週を全部抜くと何も残らない", M.runs(M.without_f(dw10, r10), 0) == [])

# 8. 基準側の記述は、後の窓が F と重ならない窓だけ（Codex round-47 の例：b＝2021-03・a＝2022-03）
D4 = d22([("2021-03", "2022-03", [0.0, 0.0, 0.1])])
F47 = (dt.date(2021, 11, 22), dt.date(2022, 3, 20))            # 段階 47 で決まった F
t("基準 99 日・後の窓 20 日", M.overlap_days(M.month_window("2021-03", 12), F47) == 99 and M.overlap_days(M.month_window("2022-03", 12), F47) == 20)
_, j1d, based, _ = M.own_ruler(D4, F47)
t("後の窓が 20 日重なる窓は基準側に入れない", based == [] and j1d == [])

print(f"test_144: {ok}/{ok + fail}")
if fail:
    raise SystemExit(1)
