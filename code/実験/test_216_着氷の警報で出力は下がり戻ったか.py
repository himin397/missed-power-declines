"""段階 73 のコードの試験（作り物の出力だけ）。使い方：.venv/bin/python -I 実験/test_216_着氷の警報で出力は下がり戻ったか.py [試すコード]"""
import importlib.util
import itertools
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m216", sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "216_着氷の警報で出力は下がり戻ったか.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
got = []


def ok(name, v):
    got.append(bool(v))
    print("通過" if v else "失敗", name, flush=True)


def stops(f, *a):
    try:
        f(*a)
    except SystemExit:
        return True
    return False


# ---------- 作り物の 3 つの冬（2016-07〜2019-06・6 基） ----------
T0, N = np.datetime64("2016-07-01", "s"), 6
n = int((np.datetime64("2019-07-01") - np.datetime64("2016-07-01")).astype(int)) * 144
g = np.random.default_rng(1)
x = np.convolve(g.normal(0, 1, n + 400), np.exp(-np.arange(400) / 60), "valid")[:n]
P = np.clip(2300 * (np.clip(8 + 2.6 * x / x.std(), 1.5, 20) / 12) ** 3, 20, 2300)[:, None] * (1 + g.normal(0, .03, (n, N)))
run, at = np.ones((n, N), bool), lambda d, h=0.0: int((np.datetime64(d) - np.datetime64("2016-07-01")).astype(int) * 144 + h * 6)
tm = lambda r, sec=0: T0 + np.timedelta64(int(r) * 600 + sec, "s")
A = at("2018-01-10", 12)
run[A:A + 13, 2], P[A:A + 13, 2] = False, 0
P[A - 6:A, 2] *= .6
P[A + 13:A + 31, 2] *= .9
for k, (d, h, rows_, after, off) in enumerate([("2017-11-05", 3, 12, .96, 0), ("2017-11-20", 5, 6, .96, 0), ("2017-12-03", 7, 36, .96, 0), ("2017-12-15", 1, 12, .96, 0), ("2018-02-11", 9, 12, .96, 0), ("2018-03-04", 2, 12, .96, 0),
                                               ("2017-10-20", 3, 12, .3, 0), ("2018-02-20", 3, 37, .3, 0), ("2018-02-25", 3, 5, .3, 0), ("2018-03-20", 3, 12, .3, 1), ("2016-12-10", 3, 12, .3, 0), ("2018-04-05", 3, 12, .3, 0)]):
    a = at(d, h)
    run[a:a + rows_, 2] = False
    P[a:a + rows_, 2] = 900 if off else 0                                     # 10 番目は、止まらずに印だけ切れた（出力は出ている）
    P[a + rows_:a + rows_ + 18, 2] *= after
rec_i, rec_on, rec_off = np.array([2, 4, 0]), np.array([tm(A, 100), tm(A, 5000), tm(at("2018-04-05", 20))]), np.array([tm(A + 13, -60), tm(A + 10), tm(at("2018-04-05", 22))])   # 最後の停止の日（04-05）は着氷の日
ice = m.ice_days(rec_on, rec_off, T0, n)
ok("着氷の日は、記録のある日の丸ごと", ice.sum() == 288 and ice[at("2018-01-10")] and ice[at("2018-01-10", 23.9)] and not ice[at("2018-01-11")])
ok("終わりの無い記録は、始まりの日だけ", m.ice_days(np.array([tm(A)]), np.array([np.datetime64("NaT")], "datetime64[s]"), T0, n).sum() == 144)
use = run & ~ice[:, None]
month = (T0 + np.arange(n) * np.timedelta64(600, "s")).astype("datetime64[M]").astype(int)
year, mon = month // 12 + 1970, month % 12 + 1


def put(P=P):
    m.Z.G.update(power=P.astype(np.float32), ok=use, run=run, dir=dirs)
    m.G.update(n=n, N=N, t0=T0, ice=ice, winter=year - (mon < 7), cold=np.isin(mon, (11, 12, 1, 2, 3, 4)), rated=2300.0, names=[f"T{k:02d}" for k in range(1, 7)], rec=(rec_i, rec_on, rec_off))


dirs = g.uniform(0, 360, n)
put()
E = [{"始まり": str(tm(at("2018-01-02"))), "終わり": str(tm(at("2018-01-04"))), "使える": False, "風車": [{"風車": 5, "始まり": str(tm(at("2018-01-02"))), "使える": False}]},
     {"始まり": str(rec_on[0]), "終わり": str(rec_off[0]), "使える": True, "風車": [{"風車": 2, "始まり": str(rec_on[0]), "使える": True}, {"風車": 4, "始まり": str(rec_on[1]), "使える": False}]},
     {"始まり": str(rec_on[2]), "終わり": str(rec_off[2]), "使える": True, "風車": [{"風車": 0, "始まり": str(rec_on[2]), "使える": True}]}]
J = m.jobs(E, 2018, 2018)
ok("使う組：使える風車だけ・記録のある風車と自分は相手にしない・前と後の出来事の端", len(J) == 2 and J[0][:2] == (2, [0, 1, 3, 5]) and J[0][2] == A and J[0][3] == A + 13 and J[0][5] == at("2018-01-04") + 1 and J[0][6] == at("2018-04-05", 20))
ok("使う組：まとまりは、使えない出来事も入れてつなぐ（01-02 と 01-10 は 6 日あきで同じ・04-05 は別）", [q[7]["まとまり"] for q in J] == [[0, 0], [1, 1]])
ok("使う組：年と風車で絞る", m.jobs(E, 2019, 2025) == [] and len(m.jobs(E, 2018, 2018, "T01")) == 1 and m.jobs(E, 2018, 2018, "T06") == [])
r = m.one(J[0])
B = r["帯"]
near = lambda v, w, e=.03: v is not None and abs(v - w) < e
ok("帯：直前の 1 時間 −40%・それより前は 0・動き出した後の 3 時間 −10%・その後は 0・前の週は 0", near(B["前 1〜0"][1], -.4) and near(B["前 2〜1"][1], 0) and near(B["後 0〜3"][1], -.1) and near(B["後 24〜72"][1], 0) and near(B["前 7〜1 日"][1], 0) and B["前 1〜0"][0] == 6 and B["後 0〜3"][0] == 18)
ok("前の週は、前の出来事（使えないものも）の終わりの 24 時間後から", B["前 7〜1 日"][0] == A - 144 - at("2018-01-04") - 1 - 144)
r3 = m.one((*J[0][:6], A + 13 + 40 * 6, J[0][7]))
ok("後の帯は、次の出来事の始まりの 6 時間前まで", r3["帯"]["後 24〜72"][0] == (40 - 6 - 24) * 6 and r3["帯"]["後 12〜24"][0] == 72)
k_, e_, f_ = m.Z.guess(2, J[0][1], np.flatnonzero(np.isin(m.G["winter"], (2016, 2018))), np.flatnonzero(m.G["winter"] == 2017))
lv = B["後 0〜3"][3] / B["後 0〜3"][0]
m.TIMES, w0 = 99, m.TIMES
s_ = m.restarts(2, k_, e_, f_, 2017, lv)
ok("②：1〜6 時間・11〜4 月・その冬・本当に止まった・着氷の日の外の 6 回だけ（中央値 −4%）", len(s_[0]) == 6 and near(np.median(s_[0]), -.04, .02) and s_[1] == 6)
lev = [f_[(k_ >= a) & (k_ < a + 18)].mean() for a in (at("2017-11-05", 3) + 12, at("2017-11-20", 5) + 6)]
m.CLOSE, c0 = 1, m.CLOSE
v1, v2 = (m.restarts(2, k_, e_, f_, 2017, x) for x in lev)
ok("②：見込みの出力がいちばん近い順", len(v1[0]) == 1 and abs(v1[2] - 1) < 1e-6 and abs(v2[2] - 1) < 1e-6 and v1[0][0] != v2[0][0] and v1[1] == 6)
m.CLOSE = c0
m.TIMES = 1.0001
ok("②：大きさが違いすぎるものは使わない", len(m.restarts(2, k_, e_, f_, 2017, lev[0])[0]) == 1 and m.restarts(2, k_, e_, f_, 2017, 1e9)[2] is None)
m.TIMES = 99
r = m.one(J[0])
m.TIMES = w0
ok("d2＝動き出した後 −（低い 1 時間の後の平均）・②の数", abs(r["d2"] - (B["後 0〜3"][1] - r["低い 1 時間の後"]["0〜3"][1])) < 1e-12 and r["低い 1 時間の後"]["0〜3"][0] >= 5 and r["②"] == 6 and r["②（大きさをそろえない）"] == 6)
ok("d＝動き出した後 −（②の中央値）・r＝戻り", abs(r["d"] - (B["後 0〜3"][1] - r["②の中央値"])) < 1e-12 and near(r["r"], 0))
deep = round(r["①で深い割合"][2] * r["①"])                                # 2 月の停止の後に入れた −70% の 1 時間が、相手の側に 2 つ入る
ok("q：警報の無い 1 時間の中で、下から 3 番目（相手の側に、もっと低い 1 時間が 2 つ）", r["①"] >= 50 and deep == 2 and abs(r["q"] - 3 / (1 + r["①"])) < 1e-12 and near(r["①の分位（5・50・95%）"][1], 0))
ok("止まっていた行・冬・学んだ行（前と次の冬の、自分が使える行）", r["止まっていた行"] == 13 and r["冬"] == 2017 and r["学んだ行"] == int((use[:, 2] & np.isin(year - (mon < 7), (2016, 2018))).sum()))
keep = P.copy()
P2 = P.copy()
P2[(year - (mon < 7)) == 2017, 2] *= 1.5
put(P2)
ok("出来事のある冬は、学ぶのに使わない", near(m.one(J[0])["帯"]["前 7〜1 日"][1], .5, .06))
put(keep)
k = np.arange(n)
e, f = np.full(n, 800.0), np.full(n, 1000.0)
f[at("2018-01-05"):at("2018-01-06")] = 700
e[at("2017-12-20"):at("2017-12-21")] = 500
H_ = m.hours(k, e, f, A, A + 13, 1000.0)
h = H_[:, 1]
days = 60 * 24 * 2
ok("①：前後 60 日・見込みが ±25% の外の日・着氷の日・出来事の 1 日前から動き出した 3 日後まで、を落とす", len(h) == days - 24 - len([a for a in range(0, n - 5, 6) if A - 144 - 5 <= a < A + 13 + 432 and True]) and (h < -.4).sum() == 24)
m.G["ice"] = ice.copy()
m.G["ice"][at("2017-12-25"):at("2017-12-26")] = True
ok("①：出来事から離れた着氷の日も使わない", len(m.hours(k, e, f, A, A + 13, 1000.0)) == len(h) - 24)
m.G["ice"] = ice
flat_e, flat_f = np.full(n, 900.0), np.full(n, 1000.0)
ok("②：ほかの冬の停止は使わない（2016-12-10 の 1 回）", m.restarts(2, k, flat_e, flat_f, 2017, 1000.0)[1] == 6 and m.restarts(2, k, flat_e, flat_f, 2016, 1000.0)[1] == 1)
ev = lambda a, b, use, *w: {"始まり": str(tm(at(a))), "終わり": str(tm(at(b))), "使える": use, "風車": [{"風車": i_, "始まり": str(tm(at(a))), "使える": u_} for i_, u_ in w]}
m.G["rec"] = (np.array([2, 2, 2]), np.array([tm(at(d)) for d in ("2018-01-10", "2018-01-16", "2018-01-22")]), np.array([tm(at(d)) for d in ("2018-01-11", "2018-01-17", "2018-01-23")]))
X_ = m.jobs([ev("2018-01-10", "2018-01-11", True, (2, True)), ev("2018-01-16", "2018-01-17", False, (2, True)), ev("2018-01-22", "2018-01-23", True, (2, True))], 2018, 2018)
m.G["rec"] = (rec_i, rec_on, rec_off)
ok("使えない出来事の風車は使わない・使えない出来事が間にあれば、前後は 1 つのまとまり", len(X_) == 2 and [q[7]["まとまり"] for q in X_] == [[0, 0], [0, 0]])
m.OTHERS, o0 = 2, m.OTHERS
Y_ = m.plain([ev("2018-01-10", "2018-01-11", True, (2, True), (4, False))], [(2, [0, 1, 3, 4, 5], A, A + 13, A, 0, n, {"出来事": str(tm(at("2018-01-10")))})], [{"動き出した": True, "止まっていた行": 13}])
m.OTHERS = o0
ok("印の無い風車：時刻が離れていて相手には入るが、同じ出来事で記録の付いた風車は、見ないし相手にもしない", [(q[0], q[1]) for q in Y_] == [(0, [1, 3, 5]), (1, [0, 3, 5]), (3, [0, 1, 5]), (5, [0, 1, 3])])
ok("①：行が 4 つに満たない 1 時間は使わない", len(m.hours(np.delete(k, np.arange(at("2017-12-01"), at("2017-12-01") + 3)), np.delete(e, np.arange(at("2017-12-01"), at("2017-12-01") + 3)), np.delete(f, np.arange(at("2017-12-01"), at("2017-12-01") + 3)), A, A + 13, 1000.0)) == len(h) - 1)
ok("帯：行が足りなければ値なし・合計も返す", m.ratio(k, e, f, 0, 2)[:2] == [2, None] and near(m.ratio(k, e, f, 0, 3)[1], -.2) and m.ratio(k, e, f, 0, 3)[2:] == [2400.0, 3000.0] and m.ratio(k, e, f, 0, 3, 4)[1] is None and m.ratio(k, e, f, 9, 3)[:2] == [0, None])
e2 = np.full(n, 1000.0)
a1, a2 = at("2017-12-05", 3), at("2017-12-30", 5)
h2 = np.array([[a, 0.0] for a in range(at("2017-11-15"), at("2017-11-15") + 38 * 6, 6)] + [[a1, -.5], [a2, -.4]])
e2[a1 + 6 + 13:a1 + 6 + 13 + 18], e2[a1 + 19 + 144:a1 + 19 + 432] = 900, 980
e2[a2 + 6 + 13:a2 + 6 + 13 + 18], e2[a2 + 19 + 144:a2 + 19 + 432] = 700, 960
q = m.lows(k, e2, np.full(n, 1000.0), h2, 13)
ok("低い 1 時間の後：下から 5%（40 のうち 2 つ）の、止まっていた分だけ後の 0〜3・24〜72 時間の平均", q["0〜3"][0] == 2 and near(q["0〜3"][1], -.2, 1e-9) and near(q["24〜72"][1], -.03, 1e-9))
h2[-1, 0] = at("2018-01-08", 5)
ok("低い 1 時間の後：着氷の日にかかるものは使わない", m.lows(k, e2, np.full(n, 1000.0), h2, 13)["24〜72"][0] == 1)
Pn = m.plain(E, J, [m.one(q) for q in J])
m.OTHERS, o0 = 2, m.OTHERS
Pl = m.plain(E, J, [m.one(q) for q in J])
m.OTHERS = o0
ok("印の無い風車：記録の付かなかった風車だけ・相手は残りの印の無い風車・時刻は本物から・相手が少なければ見ない", Pn == [(p, [q for q in (1, 2, 3, 4, 5) if q != p], *J[1][2:3], J[1][2] + 0, *J[1][4:7], {**J[1][7], "風車": f"T{p + 1:02d}", "印": False}) for p in ()] + Pn and [(q[0], q[1]) for q in Pl if q[7]["出来事"] == E[1]["始まり"]] == [(0, [1, 3, 5]), (1, [0, 3, 5]), (3, [0, 1, 5]), (5, [0, 1, 3])] and all(q[2] == A and q[3] == A + 13 for q in Pl if q[7]["出来事"] == E[1]["始まり"]) and not [q for q in Pn if q[7]["出来事"] == E[1]["始まり"]])
z_ = m.one(next(q for q in Pl if q[0] == 1))
ok("印の無い風車：同じ時刻のずれは約 0・動き出した行は本物と同じ", near(z_["帯"]["前 1〜0"][1], 0) and near(z_["帯"]["後 0〜3"][1], 0) and z_["止まっていた行"] == 13 and z_["印"] is False)

# ---------- 判定 ----------
day = lambda d: f"2020-01-01T00:00:00" if d == 0 else str(np.datetime64("2020-01-01", "s") + np.timedelta64(int(d * 86400), "s"))
mk = lambda d, w="T01", q=.01, dd=-.05, r=0.0, few=1, winter=2019, hours_=2, d2=0: {"出来事": day(d), "終わり": day(d + hours_ / 24), "風車": w, "印の付いた風車": few, "動き出した": True, "冬": winter, "q": q, "d": dd, "d2": dd if d2 == 0 else d2, "r": r, "まとまり": [int(d) // 10, int(d) // 15], "帯": {b: [6, -.1, 900.0, 1000.0] for b in [*m.BANDS, *m.AFTER, "前 7〜1 日"]}, "①": 100, "②": 9, "②の中央値": -.04, "②のいちばん遠い倍率": 1.5, "②（大きさをそろえない）": 40, "低い 1 時間の後": {"0〜3": [5, -.03], "24〜72": [5, .01]}, "止まっていた行": 13, "①で深い割合": [.1, .02, 0.0]}
V = [mk(20 * k) for k in range(20)]
a = m.judge(V)
ok("判定：全部低い・下がっている・戻った → はい 3 つ", [a[k]["答え"] for k in "123"] == [True, True, True] and a["1"]["割合"] == 1 and a["2"]["停止の後との差 d"]["まとまり"] == 20)
half = lambda k, q=.051: m.judge([mk(20 * j, q=.05 if j < k else q) for j in range(20)])["1"]
ok("判定 1：ちょうど半分で「はい」・0.05 は入り 0.051 は入らない・境目", half(10)["答え"] is True and half(9)["答え"] is False and half(10)["境目（40〜60%）"] and half(8)["境目（40〜60%）"] and not half(7)["境目（40〜60%）"])
ok("判定 1：出来事の q は風車の中央値", m.judge([mk(20 * k, w, q) for k in range(20) for w, q in (("T01", .01), ("T02", .02), ("T03", .9))])["1"]["q が 0.05 以下の出来事"] == 20 and m.judge([mk(20 * k, w, q) for k in range(20) for w, q in (("T01", .01), ("T02", .5), ("T03", .9))])["1"]["q が 0.05 以下の出来事"] == 0)
ok("判定：出来事が 14 件・まとまりが 9 なら答えない", [v["答え"] for v in m.judge(V[:14]).values()] == [None] * 3 and m.judge(V[:15])["1"]["答え"] is True and [v["答え"] for v in m.judge([mk(20 * (k // 2) + k % 2) for k in range(18)]).values()] == [None] * 3 and m.judge([mk(20 * (k // 2) + k % 2) for k in range(20)])["1"]["答え"] is True)
wide = lambda mean, s, key: m.judge([mk(20 * k, **{key: mean + (s if k % 2 else -s)}) for k in range(20)])
ok("判定 2：上の端が 0 より小さい時だけ「はい」", wide(-.05, .05, "dd")["2"]["答え"] is True and wide(-.01, .05, "dd")["2"]["答え"] is False and wide(.05, .01, "dd")["2"]["答え"] is False and wide(-.01, .05, "dd")["2"]["境目（大きい方の上の端が −1〜+1）"])
ok("判定 2：停止の後との差と、低い 1 時間の後との差の、両方が 0 より小さい時だけ「はい」", m.judge([mk(20 * k, d2=.03) for k in range(20)])["2"]["答え"] is False and m.judge([mk(20 * k, dd=.03, d2=-.05) for k in range(20)])["2"]["答え"] is False and m.judge([mk(20 * k, d2=None if k < 6 else -.05) for k in range(20)])["2"]["答え"] is None)
ok("判定 3：幅が ±2 ポイントの中の時だけ「はい」", wide(0, .02, "r")["3"]["答え"] is True and wide(.015, .03, "r")["3"]["答え"] is False and wide(-.03, .001, "r")["3"]["答え"] is False and wide(0, .1, "r")["3"]["答え"] is False)
ok("値の無い（風車・出来事）は数えない", m.judge([*V, mk(1000, q=None, dd=None, r=None)])["1"]["値のある出来事"] == 20)
K = m.knots([(day(0), day(1)), (day(8), day(9)), (day(16.01), day(17)), (day(17.5), day(40)), (day(20), day(21)), (day(46), day(47))], 7)
ok("まとまり：前までのいちばん遅い終わりから、7 日ちょうどは同じ・越えたら次", [K[q] for q in sorted(K)] == [0, 0, 1, 1, 1, 1])
S = m.spread({(day(0), 0, 0): .01, (day(1), 0, 0): .03, (day(50), 1, 0): -.08}, 0, 2)
se = np.sqrt(2 * ((4 + 8 / 3) ** 2 + (-8 + 4 / 3) ** 2)) / 3 * 6.313751514675043
ok("幅：平均は出来事の平均・まとまりを引き直した端と t の端の、広い方", S["まとまり"] == 2 and abs(S["平均"] + 4 / 3) < 1e-9 and S["引き直しの端"] == [-8, 2] and np.allclose(S["t の端"], [-4 / 3 - se, -4 / 3 + se], rtol=1e-6) and S["95%"] == S["t の端"][1] and S["5%"] == S["t の端"][0])
many = m.spread({(day(20 * k), k, k): v for k, v in enumerate([-.5] + [0.0] * 24)}, 0, 2)
ok("幅：引き直しの端の方が広い時は、そちらを使う", many["5%"] == min(many["引き直しの端"][0], many["t の端"][0]) and many["95%"] == max(many["引き直しの端"][1], many["t の端"][1]) and many["引き直しの端"][0] < many["t の端"][0])
ok("14 日のまとまりは、2 つ目の番号で", m.spread({(day(0), 0, 0): .01, (day(1), 1, 0): .03, (day(50), 2, 1): -.08}, 1, 2)["まとまり"] == 2)
ok("記述へ移した問いは答えない", [v["答え"] for v in m.judge(V, ("2", "3")).values()] == [True, None, None])
yes = {"はい": True, "いいえ": False, "なし": None}
want = {}
for a_, c_, b_ in itertools.product(yes, repeat=3):
    want[a_, c_, b_] = ("半分に届かなかった", "見えたとは言えない例") if a_ == "いいえ" else ("数が足りず", "入れない") if a_ == "なし" else ("戻ったとは言えない", "見えたとは言えない例（警報の時刻に低かった）") if c_ != "はい" else ("動き出した後も残り、1〜3 日で戻った", "下がって戻った例") if b_ == "はい" else ("低い時を選んだことで出る分と分けていない", "見えたとは言えない例（警報の時刻に低かった）")
ok("終え方：27 通りの全部が、取り決めの表のとおり", all(v[0] in (w := m.ending({"1": {"答え": yes[a_]}, "3": {"答え": yes[c_]}, "2": {"答え": yes[b_]}}))[0] and w[1] == v[1] for (a_, c_, b_), v in want.items()))

# ---------- ファイルを通す ----------
d = tempfile.mkdtemp()
json.dump({"発電所": "Hill", "年": [2019, 2025], "一覧": [*V, {**mk(900), "動き出した": False, "q": None, "d": None, "r": None}, mk(910, few=9, winter=2022)], "印の無い風車": [mk(0, "T09", .5, 0.0), mk(0, "T10", .04, .02), mk(20, "T09", None, None, None)]}, open(os.path.join(d, "a.json"), "w"))
m.decide(os.path.join(d, "a.json"), os.path.join(d, "b.json"))
v = json.load(open(os.path.join(d, "b.json")))
w = v["分けて見た値（判定にしない）"]
ok("判定の出力：数・分けて見た値・記述", (v["（風車・出来事）"], v["出来事"], v["動き出さなかったもの"]) == (22, 22, 1) and v["判定"]["1"]["値のある出来事"] == 21 and w["印の付いた風車が 5 基以下"]["1"]["値のある出来事"] == 20 and w["改修の冬（2022/23）を除く"]["1"]["値のある出来事"] == 20 and w["冬ごとの q が 0.05 以下の出来事"] == {"2019": [20, 20], "2022": [1, 1]} and v["3c 節の札"] == "下がって戻った例" and np.allclose(v["記述"]["深い低下の割合 %（−20・−30・−40% 以下）"]["見込みの出力をそろえた、着氷の日の外の 1 時間（風車・出来事の平均）"], [10, 2, 0]) and v["記述"]["深い低下の割合 %（−20・−30・−40% 以下）"]["警報の直前（風車・出来事）"] == [0, 0, 0] and v["記述"]["帯"]["前 1〜0"]["25・50・75%"][1] == -10)
u = v["記述"]
ok("記述：合計どうし・冬を抜く・低い 1 時間の後・値の無かった理由・②の数", np.allclose(u["合計どうしの d・d2・r %"], [100 * (.9 / .96 - 1), 100 * (.9 / .97 - 1), 0]) and np.allclose(u["冬を 1 つずつ抜いた d・d2・r の平均 %"]["2022"], [-5, -5, 0]) and np.allclose([u["低い 1 時間（下から 5%）の後 %"][x] for x in ("0〜3", "24〜72")], [[22, -3], [22, 1]]) and u["値の無かった（風車・出来事）"]["q"] == 1 and u["②の数の中央値（使った・そろえない）"] == [9, 40] and u["②のいちばん遠い倍率の中央値"] == 1.5)
D_ = m.describe([mk(0, dd=-.05), mk(20, dd=-.10, winter=2022), {**mk(40, dd=None, d2=None), "帯": {**mk(40)["帯"], "後 0〜3": [0, None, 0.0, 0.0]}, "②": 0, "d2": None}])
ok("記述：冬を抜くと、その冬の値が入らない・②が足りない数に、帯の行が足りないものを入れない", np.allclose(D_["冬を 1 つずつ抜いた d・d2・r の平均 %"]["2022"], [-5, -5, 0]) and np.allclose(D_["冬を 1 つずつ抜いた d・d2・r の平均 %"]["2019"], [-10, -10, 0]) and D_["値の無かった（風車・出来事）"]["d"] == 1 and D_["値の無かった（風車・出来事）"]["d：②が足りない"] == 0)
u = v["印の無い風車（同じ時刻・判定にしない）"]
ok("印の無い風車のまとめ", u["（風車・出来事）"] == 3 and u["q"]["値のあるもの"] == 2 and u["q が 0.05 以下の割合 %"] == 50 and u["出来事の平均"]["d"]["平均"] == 1)
json.dump({"発電所": "Hill", "年": [2019, 2025], "印の無い風車": [], "一覧": [V[0], V[0]]}, open(os.path.join(d, "c.json"), "w"))
ok("同じ組が 2 度ある・出力が既にある時は止まる", stops(m.decide, os.path.join(d, "c.json"), os.path.join(d, "e.json")) and stops(m.decide, os.path.join(d, "a.json"), os.path.join(d, "b.json")))

os.makedirs(os.path.join(d, "段階14", "配列2"))
os.makedirs(os.path.join(d, "段階71"))
L = 366 * 144 + 365 * 144
R_ = np.ones((L, 21), bool)
on = np.array(["2016-03-05T10:00:00", "2017-03-05T10:00:00"], "datetime64[s]")
off = np.array(["2016-03-06T10:00:00", "NaT"], "datetime64[s]")
cold = m.ice_days(on, off, np.datetime64("2016-01-01", "s"), L)
U = R_ & ~cold[:, None]
np.savez(os.path.join(d, "段階71", "印_Hill.npz"), start=np.datetime64("2016-01-01", "s"), run=R_, i=np.array([3, 4]), on=on, off=off)
save = lambda U: [np.savez(os.path.join(d, "段階14", "配列2", f"{y}.npz"), power=np.full((len(q), 21), 500, np.float32), yaw=np.zeros((len(q), 21), np.float32), ok=q) for y, q in ((2016, U[:366 * 144]), (2017, U[366 * 144:]))]
save(U)
m.start(d, "Hill", 2017, 2017)
W, p1, p2 = m.Z.G["power"], (31 + 29 + 4) * 144, (366 + 31 + 28 + 4) * 144
ok("開いてよい年の外の、着氷の日の出力は消す（2016-03-05・06）・中の年は残す・ほかの日は残す", np.isnan(W[p1:p1 + 288]).all() and not m.Z.G["run"][p1:p1 + 288].any() and (W[p2:p2 + 144] == 500).all() and np.isfinite(W).sum() == (L - 288) * 21 and m.Z.G["run"][p2:p2 + 144].all())
ok("冬の名前・寒い月", m.G["winter"][0] == 2015 and m.G["winter"][(31 + 29 + 31 + 30 + 31 + 29) * 144] == 2015 and not m.G["cold"][(366 - 31 - 30 - 5) * 144] and m.G["cold"][(366 - 31 - 30 + 2) * 144] and m.G["winter"][(31 + 29 + 31 + 30 + 31 + 30) * 144] == 2016 and m.G["cold"][0] and not m.G["cold"][(31 + 29 + 31 + 30) * 144] and m.row("2016-01-02T00:05:00") == 144)
U[p1 + 5, 0] = True
save(U)
ok("使える行が着氷の日にあれば止まる", stops(m.start, d, "Hill", 2017, 2017))
print(f"{sum(got)}/{len(got)}")
sys.exit(0 if all(got) else 1)
