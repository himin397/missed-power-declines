"""段階 71 の数え方の試験（作り物の印だけ）。使い方：.venv/bin/python -I 実験/test_210_着氷の出来事を数える.py [試すコード]"""
import importlib.util
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m210", sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "210_着氷の出来事を数える.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
T0, N, n = np.datetime64("2020-01-01", "s"), 21, 60 * 144
got = []


def ok(name, v):
    got.append(bool(v))
    print("通過" if v else "失敗", name)


def at(day, hour=0.0, sec=0):
    return T0 + np.timedelta64(int(round((day * 24 + hour) * 3600)) + sec, "s")


def run_(*a, o=None, run=None, N=N, n=n, has=None):
    """a＝(風車, 始まり, 終わり[, 番号]) の並び"""
    i, on, off, code = (np.array([(*x, 8210)[q] for x in a]) for q in range(4))
    return m.count(np.ones((n, N), bool) if run is None else run, np.ones((n, N), bool) if has is None else has, T0, i, on.astype("datetime64[s]"), off.astype("datetime64[s]"), code, {8210, 8230}, o or m.MAIN)


one = (3, at(20, 12), at(20, 14))
E = run_(one)
w = E[0]["風車"][0]
ok("1 基だけの記録は使える", len(E) == 1 and E[0]["使える"] and w["相手"] == 20)
ok("前は 36 行・基準と戻りは 7 日", (w["前"], w["基準"], w["戻り"]) == (36, 7 * 144, 7 * 144))
many = lambda k: [(j, at(20, 12, 60 * j), at(20, 14)) for j in range(k)]
ok("11 基に付いた時（相手 10＝半分）は使える", run_(*many(11))[0]["使える"])
ok("12 基に付いた時（相手 9）は使えない", not run_(*many(12))[0]["使える"] and run_(*many(12))[0]["風車"][0]["前"] == 0)
ok("全部に付いた時は使えない", not run_(*many(21))[0]["使える"])
ok("相手の割合 25% なら 12 基でも使える", run_(*many(12), o={**m.MAIN, "相手の割合": .25})[0]["使える"])
a, b = one, lambda h, sec=0: (5, at(20, 14 + h, sec), at(20, 16 + h, sec))
ok("24 時間ちょうどの空きは同じ出来事", len(run_(a, b(24))) == 1)
ok("24 時間と 1 秒の空きは別の出来事", len(run_(a, b(24, 1))) == 2)
ok("48 時間の空きの決まりなら、つながる", len(run_(a, b(40), o={**m.MAIN, "空き": 48})) == 1)
ok("つなぎは、前までのいちばん遅い終わりから", len(run_((1, at(20), at(23)), (2, at(20, 1), at(20, 2)), (3, at(23, 20), at(23, 21)))) == 1)
r = np.ones((n, N), bool)
p = 20 * 144 + 72
r[p - 36:p - 18, 3] = False
ok("前の行が 18 なら使える", run_(one, run=r)[0]["使える"] and run_(one, run=r)[0]["風車"][0]["前"] == 18)
r[p - 1, 3] = False
ok("前の行が 17 なら使えない", not run_(one, run=r)[0]["使える"])
r = np.ones((n, N), bool)
r[p - 36:p, [j for j in range(11) if j != 3]] = False
ok("相手が運転しているのが半分（10 基）なら使える", run_(one, run=r)[0]["使える"])
r[p - 36:p, 11] = False
ok("相手が 9 基なら使えない", not run_(one, run=r)[0]["使える"])
v = run_(a, b(24, 1))
ok("基準は、前の出来事の終わりより後だけ", v[1]["風車"][0]["基準"] == 143 and not v[1]["使える"] and run_(a, b(25))[1]["風車"][0]["基準"] == 149 and run_(a, b(25))[1]["使える"])
ok("戻りは、次の出来事の始まりの前だけ", v[0]["風車"][0]["戻り"] == 143 and not v[0]["使える"])
r = np.ones((n, N), bool)
r[20 * 144 + 84 + 1 + 143:, 3] = False
ok("戻りが 143 行なら使えない", not run_(one, run=r)[0]["使える"])
r[20 * 144 + 84 + 1 + 143, 3] = True
ok("戻りが 144 行なら使える", run_(one, run=r)[0]["使える"])
r = np.ones((n, N), bool)
r[:p - 143, 3] = False
ok("基準が 143 行なら使えない", run_(one, run=r)[0]["風車"][0]["基準"] == 143 and not run_(one, run=r)[0]["使える"])
v = run_((5, at(19, 11), at(19, 12)), one)
ok("24 時間前までに記録の終わった風車は、相手にしない", len(v) == 1 and v[0]["風車"][0]["風車"] == 3 and v[0]["風車"][0]["相手"] == 19)
v = run_((5, at(18, 12), at(19, 12, -1)), (6, at(19, 11), at(19, 12, 1800)), one)
ok("24 時間より前に終わった風車は、同じ出来事でも相手にする", len(v) == 1 and [q["相手"] for q in v[0]["風車"] if q["風車"] == 3] == [19])
ok("6 時間後までに始まる風車は、相手にしない", run_(one, (7, at(20, 18), at(20, 19)))[0]["風車"][0]["相手"] == 19)
ok("6 時間より後に始まる風車は、相手にする", run_(one, (7, at(20, 18, 1), at(20, 19)))[0]["風車"][0]["相手"] == 20)
v = run_((3, at(20, 12), np.datetime64("NaT")))
ok("終わりの無い記録は、その日の終わりまで", v[0]["終わり"] == str(at(21)))
ok("期間の外に始まる記録は使わない", run_((3, at(-1), at(-1, 1)), one)[0]["始まり"] == str(at(20, 12)) and len(run_(one, (3, at(60), at(60, 1)))) == 1)
try:
    run_((3, at(20, 12), at(20, 11)))
    ok("終わりが始まりより前なら止まる", False)
except SystemExit:
    ok("終わりが始まりより前なら止まる", True)
ok("同じ風車の 2 つ目の記録は、初めの時刻で数える", [q["始まり"] for q in run_(one, (3, at(20, 16), at(20, 18)))[0]["風車"]] == [str(at(20, 12))])
ok("1 基でも使えれば、出来事は使える", (lambda v: v[0]["使える"] and sum(q["使える"] for q in v[0]["風車"]) == 1)(run_(one, (8, at(20, 13), at(20, 15)), run=np.where((np.arange(N) == 8)[None], False, np.ones((n, N), bool)))))

r = np.ones((n, N), bool)
r[p:p + 12, 8] = False
v = run_(one, (8, at(20, 15), at(20, 16)), run=r)[0]["風車"]
ok("後から付いた風車は、その風車の時刻で数える", [(q["始まり"], q["前"]) for q in v] == [(str(at(20, 12)), 36), (str(at(20, 15)), 36 - 12)])
ok("前の時間を変えると、窓の長さが変わる", [run_(one, o={**m.MAIN, "前の時間": h})[0]["風車"][0]["前"] for h in (3, 12)] == [18, 72])
v = run_((*one, 8230), (3, at(20, 16), at(20, 17), 8210), (4, at(20, 13), at(20, 14), 8230), (9, at(20, 13), at(20, 14), 6542))
ok("解除の知らせ（6542）は始まりに数えず、相手からは外す・番号は風車ごとに集める", [(q["風車"], q["番号"], q["相手"]) for q in v[0]["風車"]] == [(3, [8210, 8230], 18), (4, [8230], 18)])
v = run_((*one, 8230), (5, at(20, 13), at(20, 14), 8210), o={**m.MAIN, "除く番号": (8230,)})
ok("除く番号は、始まりに数えず、相手からは外す", [(q["風車"], q["相手"]) for q in v[0]["風車"]] == [(5, 19)])
r = np.ones((n, N), bool)
r[p - 20:p, 3] = False
ok("前の値の記録の数", run_(one, has=r)[0]["風車"][0]["前の値の記録"] == 16)
far = lambda gap, s=0: [q["前後 7 日に別の出来事が無い"] for q in run_(one, (5, at(20, 14 + 24 * gap, s), at(20, 15 + 24 * gap)))]
ok("前後 7 日に別の出来事が無いか（ちょうど 7 日は「ある」）", far(7) == [False, False] and far(7, 1) == [True, True])
ok("同・3 つ並ぶ時は、後ろだけ離れていても「ある」", [q["前後 7 日に別の出来事が無い"] for q in run_((1, at(10), at(10, 1)), (2, at(12), at(12, 1)), (3, at(30), at(30, 1)))] == [False, False, True])
ok("冬の名前", [m.winter(x) for x in ("2019-06-30", "2019-07-01", "2020-01-05", "1999-12-01")] == ["2018/19", "2019/20", "2019/20", "1999/00"])
e = lambda t, *w: {"始まり": t, "終わり": t, "前後 7 日に別の出来事が無い": t < "2019-06", "風車": [{"風車": a, "番号": c, "前": b, "基準": 500, "戻り": k, "前の値の記録": h, "使える": u} for a, c, b, k, h, u in w], "使える": any(x[-1] for x in w)}
v = m.tell([e("2018-12-30", (1, [8230], 30, 500, 36, True)), e("2019-01-02", (1, [8230], 30, 500, 36, True), (2, [102, 8230], 3, 500, 36, False)), e("2019-11-02", (3, [102, 8230], 30, 500, 36, True), (2, [8230], 3, 3, 4, False)), e("2020-01-02", (1, [8230], 0, 500, 0, False))], 3)
w = v["使える発電所の出来事のうち"]
ok("まとめ：使える出来事の内訳", (v["発電所の出来事"], v["うち、印の付いた風車が半分以下"], v["うち、印の付いた風車が 1 基だけ"], v["使える発電所の出来事"], v["使える（風車・出来事）"], v["使える風車の種類"]) == (4, 2, 2, 3, 3, 2) and list(w.values()) == [1, 2, 1, 2])
ok("まとめ：足りない理由・冬・年・月", list(v["足りない理由（風車・出来事の数。重なりあり）"].values()) == [3, 2, 0, 1, 6] and v["使える発電所の出来事・冬ごと"] == {"2018/19": 2, "2019/20": 1} and v["同・年ごと"] == {"2018": 1, "2019": 2, "2020": 0} and v["同・月ごと"] == {"01": 1, "11": 1, "12": 1})
d = tempfile.mkdtemp()
m.SITES = {"Hill": ("2020-01-01", "2022-01-01")}
L = int((np.datetime64("2022-01-01") - np.datetime64("2020-01-01")) / np.timedelta64(10, "m"))


def save(name, k, gap=30):
    on = np.array([at(20 + gap * q, 12) for q in range(k)], "datetime64[s]")
    np.savez(os.path.join(d, name), site="Hill", start=T0, run=np.ones((L, N), bool), has=np.ones((L, N), bool), code=np.where(np.arange(k) < 4, 102, 8230), i=np.arange(k) % 3, on=on, off=on + np.timedelta64(7200, "s"))
    m.main_count(os.path.join(d, name), os.path.join(d, name + ".json"))
    return json.load(open(os.path.join(d, name + ".json"), encoding="utf-8"))


J, K = save("a.npz", 10), save("b.npz", 9)
key = "次へ進む（使える発電所の出来事が 10 件以上）"
ok("10 件なら進む・9 件なら進まない", J[key]["Hill"] is True and K[key]["Hill"] is False)
Y = save("c.npz", 10, 60)["発電所ごと"]["Hill"]["同・年ごと"]
ok("年をまたぐ時の、年ごとの数", Y == {"2020": 6, "2021": 4})
v = J["発電所ごと"]["Hill"]
ok("まとめの数", (v["発電所の出来事"], v["使える発電所の出来事"], v["使える（風車・出来事）"], v["使える風車の種類"], v["うち、印の付いた風車が半分以下"]) == (10, 10, 10, 3, 10))
ok("番号ごとの記録の数・ほかの数え方（番号を除く）", v["着氷の記録（番号ごと）"]["102"] == 4 and v["着氷の記録（番号ごと）"]["8230"] == 6 and [x for k, x in v["ほかの数え方での、使える発電所の出来事"].items() if "8230" in k] == [4] and len(v["ほかの数え方での、使える発電所の出来事"]) == 7)
ok("境目は 8〜12 件", J["_境目（8〜12 件）"]["Hill"] is True)
try:
    m.main_count(os.path.join(d, "a.npz"), os.path.join(d, "a.npz.json"))
    ok("出力が既にあれば止まる", False)
except SystemExit:
    ok("出力が既にあれば止まる", True)
print(f"{sum(got)}/{len(got)}")
sys.exit(0 if all(got) else 1)
