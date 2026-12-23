"""段階 72 のコードの試験（作り物の出力だけ）。使い方：.venv/bin/python -I 実験/test_214_着氷の警報の前後の出力.py"""
import importlib.util
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m214", os.path.join(HERE, "214_着氷の警報の前後の出力.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
got = []


def ok(name, v):
    got.append(bool(v))
    print("通過" if v else "失敗", name, flush=True)


n, N, g, t0 = 450 * 144, 8, np.random.default_rng(1), np.datetime64("2016-01-01", "s")
x = np.zeros(n)
for k in range(1, n):
    x[k] = .98 * x[k - 1] + g.normal(0, .2)
wind = np.clip(8 + 2.2 * x, 1, 20)
P = np.clip(2300 * (wind / 12) ** 3, 0, 2300)[:, None] * (1 + g.normal(0, .04, (n, N)))
at = lambda d, h=0.0: int(d * 144 + h * 6)
A, hold = at(20, 12), 13                                                     # 2016 年の出来事：警報は 20 日目の 12 時・13 行（2 時間と少し）止まる
run = np.ones((n, N), bool)
run[A:A + hold, 3] = False
P[A:A + hold, 3] = 0
P[A - 36:A, 3] *= .8                                                         # 前の 6 時間は −20%・動き出してから 3 時間は −10%
P[A + hold:A + hold + 18, 3] *= .9
year = 2016 + np.arange(n) * 3 // n
ok_ = run.copy()
ok_[at(20):at(21)] = False
tm = lambda r, sec=0: t0 + np.timedelta64(int(r) * 600 + sec, "s")
rec = (np.array([3, 5]), np.array([tm(A, 100), tm(A, 4000)], "datetime64[s]"), np.array([tm(A + hold, -60), tm(A + 10)], "datetime64[s]"), np.array([8230, 8230]))
m.G.update(power=P.astype(np.float32), yaw=np.zeros((n, N)), ok=ok_, run=run, dir=g.uniform(0, 360, n), t0=t0, year=year, rec=rec)
E = [{"始まり": str(rec[1][0]), "終わり": str(rec[2][0]), "使える": True, "風車": [{"風車": 3, "始まり": str(rec[1][0]), "使える": True}, {"風車": 5, "始まり": str(rec[1][1]), "使える": False}]}]
J = m.jobs(E)
ok("使える風車だけ・相手から、記録の付いた風車と自分を外す", len(J) == 1 and J[0][0] == 3 and J[0][1] == [0, 1, 2, 4, 6, 7] and J[0][2] == A)
r = m.one(J[0])
b = r["帯"]
near = lambda v, w, e=.03: v is not None and abs(v - w) < e
ok("前の帯：6 時間は約 −20%・それより前と基準は約 0", all(near(b[k][1], -.2) for k in ("前 6〜3", "前 3〜2", "前 2〜1", "前 1〜0", "(a) 前 6〜2")) and near(b["前 24〜12"][1], 0) and near(b["前 12〜6"][1], 0) and near(b["基準 前 7〜1 日"][1], 0))
ok("後の帯：動き出してから 3 時間は約 −10%・その後は約 0", all(near(b[k][1], -.1) for k in ("後 0〜1", "後 1〜3", "(b) 後 0〜3")) and near(b["後 3〜6"][1], 0) and near(b["後 24〜72"][1], 0))
ok("行の数・止まっていた時間", b["前 1〜0"][0] == 6 and b["(b) 後 0〜3"][0] == 18 and abs(r["止まっていた時間"] - hold / 6) < 1e-9)
J2 = [(*J[0][:5], A + hold + 12, *J[0][6:])]
ok("次の記録が始まったら、後の帯はそこで切る", m.one(J2[0])["帯"]["(b) 後 0〜3"][0] == 12 and m.one(J2[0])["帯"]["後 24〜72"][0] == 0)
keep = m.G["power"].copy()
m.G["power"][A - 36:A, 5] = 0
ok("記録の付いた風車の出力が変わっても、値は変わらない", m.one(J[0])["帯"] == b)
m.G["power"][:] = keep
m.G["power"][year == 2016, 3] *= 1.5
ok("出来事のある年は、学ぶのに使わない（その年の出力を 1.5 倍にすると、基準も 1.5 倍に見える）", near(m.one(J[0])["帯"]["基準 前 7〜1 日"][1], .5, .06))
m.G["power"][:] = keep
F = m.fakes(J, [r], False)
ok("にせの警報：着氷の記録の前後 7 日と 11〜4 月は選ばない", not F[0][-3][:at(121)].any() and F[0][-3][at(122)] and not F[0][-3][at(306)])
f = m.fake((*F[0][:8], -.06, *F[0][9:]))
v = f[0]["帯"]
W = m.fake((*m.fakes(J, [r], True)[0][:8], -.06, *m.fakes(J, [r], True)[0][9:12], 600.0))
ok("大きさもそろえる：10 行まで（足りなければ全部）選び、どれも、最後の 1 時間の見込みが 600 kW の ±25%・ずれは −6% の ±2 ポイント", len(f) == 1 and len(W) == min(10, W[0]["選べた行"]) > 3 and all(449 <= q["帯"]["前 1〜0"][3] / q["帯"]["前 1〜0"][0] <= 751 and abs(q["帯"]["前 1〜0"][1] + .06) <= .0201 for q in W))
ok("大きさの目標は、本物の最後の 1 時間の見込み", abs(m.fakes(J, [r], True)[0][-1] - b["前 1〜0"][3] / 6) < 1e-9 and m.fakes(J, [r], False)[0][-1] is None)
ok("にせの警報：最後の 1 時間だけ低く、ほかの帯は約 0（ばらつきで低い行を選んだだけなので、前後には残らない）", near(v["前 1〜0"][1], -.06, .021) and near(v["(a) 前 6〜2"][1], 0) and near(v["(b) 後 0〜3"][1], 0))
mk = lambda e, w, b, few=2, **q: {"出来事": e, "風車": w, "印の付いた風車": few, "帯": b, **q}
L = m.lump([mk("a", "T01", b), mk("a", "T02", b), mk("c", "T01", v, 9), None])
ok("まとめ：風車を出来事の中で平均してから、出来事で平均する・(c) は (b) − 後 24〜72・5 基以下だけ", L["(a) 前 6〜2"]["出来事"] == 2 and abs(L["(a) 前 6〜2"]["平均 %"] - 50 * (b["(a) 前 6〜2"][1] + v["(a) 前 6〜2"][1])) < 1e-9 and abs(L["(c) 戻り"]["平均 %"] - 50 * (b["(b) 後 0〜3"][1] - b["後 24〜72"][1] + v["(b) 後 0〜3"][1] - v["後 24〜72"][1])) < 1e-9 and m.lump([mk("c", "T01", v, 9)], 5)["(a) 前 6〜2"]["出来事"] == 0)
for y in ([2019], [2018, 2019], [2016, 2018]):
    try:
        m.read("/なし", y)
        ok(f"開けない年で止まる {y}", False)
    except SystemExit:
        ok(f"開けない年で止まる {y}", True)
flat = lambda x, rows=18: {n: [rows, x, 1000.0 * (1 + x), 1000.0] for n in [*m.PRE, *m.POST, "基準 前 7〜1 日"]}
near2 = lambda p, q: abs(p - q) < 1e-9
L = m.lump([[mk("a", "T01", flat(-.2)) for _ in range(10)], [mk("a", "T02", flat(0.0))], mk("b", "T01", flat(-.4))])["(b) 後 0〜3"]
ok("まとめの順：反復 → 風車 → 出来事（−20% が 10 例・0% が 1 例なら、出来事は −10%）", near2(L["平均 %"], -25) and near2(L["合計で割った %"], -25) and L["出来事"] == 2)
short = {**flat(-.3), "(b) 後 0〜3": [2, -.3, 700.0, 1000.0]}
ok("(b) が 2 行しか無ければ、(b) にも (c) にも入らない", m.value(short, "(b) 後 0〜3") is None and m.value(short, "(c) 戻り") is None and m.value(short, "(a) 前 6〜2") is not None)
q = importlib.util.spec_from_file_location("m215", os.path.join(HERE, "215_段階72の組をそろえて並べる.py"))
z = importlib.util.module_from_spec(q)
q.loader.exec_module(z)
fk = lambda e, w, b, day, good=50: mk(e, w, b, 選べた行=good, にせの時刻=f"{day}T00:00:00")
D1, D2, D3, D4 = "2016-01-05T00:00:00", "2016-02-05T00:00:00", "2016-03-05T00:00:00", "2016-03-08T00:00:00"
Ar = [mk(D1, "T01", short), mk(D1, "T02", flat(-.2)), mk(D2, "T01", flat(-.4)), mk(D3, "T01", flat(-.6)), mk(D4, "T01", flat(-.6)), mk(D4, "T02", flat(-.9))]
Af = [[fk(D1, "T01", flat(-.9), "2016-06-01")], [fk(D1, "T02", flat(-.1), "2016-06-01"), fk(D1, "T02", short, "2016-07-20")], [fk(D2, "T01", flat(-.1), "2016-06-05")], [fk(D3, "T01", flat(-.2), "2016-08-01")], [fk(D4, "T01", flat(-.2), "2016-10-01")], [fk(D4, "T02", flat(0.0), "2016-10-01", 9)]]
W = z.align(Ar, Af)
w = W["(b) 後 0〜3"]
ok("帯ごとにそろえる：本物が 2 行しか無い組は、その帯ではにせの側も落とす・10 行未満の中から選んだ組は使わない", (w["組"], w["出来事"], W["(a) 前 6〜2"]["組"], W["(c) 戻り"]["組"]) == (4, 4, 5, 4) and near2(w["本物 平均 %"], -45) and near2(w["にせ 平均 %"], -15) and near2(w["差（平均どうし）"], -30) and near2(w["差（合計どうし）"], -30))
ok("まとまり：にせの日が 7 日以内の出来事（1 と 2）・本物が 7 日以内の出来事（3 と 4）は、1 つに数える", w["まとまり"] == 2)
import json, tempfile
tmp = tempfile.mkdtemp()
json.dump({"一覧": [*Ar, None], "にせの一覧": [*Af, None]}, open(os.path.join(tmp, "a.json"), "w"))
z.main(os.path.join(tmp, "a.json"), os.path.join(tmp, "b.json"))
v = json.load(open(os.path.join(tmp, "b.json")))
ok("215 の出力が書けて、数が合う", (v["本物の組"], v["にせが 1 行でも選べた組"], v["にせが 10 行以上の中から選べた組"], v["にせの行"], v["にせの行・7 日以内をつないだまとまり"]) == (6, 6, 5, 7, 4) and v["帯ごとにそろえた比べ"]["(b) 後 0〜3"]["組"] == 4 and v["にせが 10 行以上の中から選べなかった組（本物だけ）"]["(a) 前 6〜2"]["出来事"] == 1)
m.G["year"][:] = np.where(np.arange(n) < A + 5, 2016, 2017 + (np.arange(n) > 300 * 144))
k_ = m.learn(2017, A - 7 * 144, A + 3 * 144)
ok("年をまたぐ時も、見る行を学ぶ行から外す", not np.isin(np.arange(A - 7 * 144, A + 3 * 144), k_).any() and np.isin(np.arange(A - 8 * 144, A - 7 * 144), k_).all() and not (m.G["year"][k_] == 2017).any())
seen = []
keep_g, m.guess = m.guess, lambda i, p, tr, rows: (seen.append((tr, rows)), keep_g(i, p, tr, rows))[1]
m.one((*J[0][:6], 2017, J[0][7]))
ok("one は、その学ぶ行を使う", not np.intersect1d(*seen[0]).size)
print(f"{sum(got)}/{len(got)}")
sys.exit(0 if all(got) else 1)
