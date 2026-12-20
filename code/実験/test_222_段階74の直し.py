"""222 の試験（作り物のデータだけ）。使い方：.venv/bin/python -I 実験/test_222_段階74の直し.py [コードのあるフォルダ]"""
import importlib.util
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m222", os.path.join(HERE, "222_段階74の直し.py"))
Z = importlib.util.module_from_spec(s)
s.loader.exec_module(Z)
A, C = Z.A, Z.C
C.A = A
R = []
ok = lambda name, v: R.append((name, bool(v)))


def stops(f, *a):
    try:
        f(*a)
    except SystemExit:
        return True
    return False


A.SITES.clear()
A.SITES["Hill"] = {"T": ["a", "b", "c", "d"], "rated": 1000.0, "first": "2013-01-01", "design": ("2012-01", "2014-01"), "watch": ("2014-01", "2016-01"), "every": 1}
X = A.windows("Hill")
ok("作り物：窓は 7 つ", X == ["2014-01", "2014-04", "2014-07", "2014-10", "2015-01", "2015-04", "2015-07"])

# ---- 拾えたの定義（重大 1）
ok("元からの警報に隣で鳴っても、拾えたに入れない", not Z.grown("Hill", 0, {"2014-10"}, {"2014-10", "2015-01"}))
ok("離れて鳴れば、拾えた", Z.grown("Hill", 0, {"2014-01"}, {"2014-01", "2014-10"}))
ok("2 つの警報をつないで 1 つにしたら、拾えたに入れない", not Z.grown("Hill", 0, {"2014-01", "2014-07"}, {"2014-01", "2014-04", "2014-07"}))
ok("元の警報が無ければ、1 つ鳴れば拾えた", Z.grown("Hill", 0, set(), {"2014-04"}) and not Z.grown("Hill", 0, set(), set()))
ok("警報が移っただけなら、拾えたに入れない", not Z.grown("Hill", 0, {"2014-01"}, {"2014-10"}))

# ---- 365 日で戻る（重大 2）
t, v = np.arange(0, 800 * 144, 144), np.full(800, 500.0)
w = Z.lowered(v, t, 10 * 144, (10 + 365) * 144, 1000.0, .1)
ok("戻る低下：始まりの日から 365 日ぶんだけ下がる", (w[:10] == 500).all() and (w[10:375] == 450).all() and (w[375:] == 500).all())
ok("戻る低下：定格の近くは下げない", (Z.lowered(np.full(800, 980.0), t, 0, 10 ** 9, 1000.0, .1) == 980).all())
ok("窓の終わりが 365 日を越えるか", not Z.late("2014-07", "2014-01-01") and Z.late("2014-10", "2014-01-01") and Z.late("2014-07", "2013-12-31"))
N = 1095 * 144
rg = np.random.default_rng(3)
base = np.clip(500 + 400 * np.sin(np.arange(N) / 300.0) + rg.normal(0, 60, N), 5, 1000)
P = np.clip(base[:, None] * (1 + rg.normal(0, .01, (N, 4))), 5, 1000).astype(np.float32)


class Line:
    def __init__(self, x, y):
        self.c = float((x[:, -1] * y).sum() / (x[:, -1] ** 2).sum())

    def predict(self, x):
        return self.c * x[:, -1]


A.M.fit = Line
tmp = tempfile.TemporaryDirectory()
A.write(tmp.name, "Hill", P, np.ones((N, 4), bool), np.full(N, 200.0))
A.start(tmp.name)
B = pd.DataFrame([A.plain(("Hill", i, x)) for i in range(4) for x in X])
f0 = {(i, x): f for i, x, f in B[["i", "x", "見込み"]].itertuples(index=False)}
near = [(x, k, f0[0, x]) for x, k in A.near("Hill", "2014-01-10")]
r = pd.DataFrame(Z.both_ends(("Hill", 0, "2014-01-10", .05, near))).set_index("x")
ok("続く低下の値は、218 と同じ", all(abs(r["続く"][x] - A.shifted("Hill", 0, x, k, "2014-01-10", .05, f)) < 1e-12 for x, k, f in near))
ok("戻る低下：終わりが 365 日の中の窓では、続く低下と同じ", all(r["続く"][x] == r["戻る"][x] for x in r.index if not Z.late(x, "2014-01-10")))
ok("戻る低下：365 日を越える窓では、ずれが小さい", all(r["戻る"][x] > r["続く"][x] + 1e-4 for x in r.index if Z.late(x, "2014-01-10")) and any(Z.late(x, "2014-01-10") for x in r.index))

# ---- 低下が終わった後の窓（round-95 の後に足した）
ok("終わった後の窓：始まり ≤ 窓の頭の 12 か月前 ＜ 始まり＋365 日", Z.after("Hill", "2014-01-10") == ["2015-04", "2015-07"] and Z.after("Hill", "2014-01-01") == ["2015-01", "2015-04", "2015-07"] and Z.after("Hill", "2013-04-01") == ["2014-04", "2014-07", "2014-10", "2015-01"] and Z.after("Hill", "2014-05-01") == ["2015-07"] and Z.after("Hill", "2014-07-02") == [])
ok("終わった後の窓：関わる窓とは重ならず、間も空かない", all(not set(Z.after("Hill", d)) & {x for x, _ in A.near("Hill", d)} and [x for x, _ in A.near("Hill", d)] + Z.after("Hill", d) == [x for x in X if x in {w for w, _ in A.near("Hill", d)} | set(Z.after("Hill", d))] for d in ("2014-01-01", "2014-01-10", "2014-04-01", "2014-06-30")))
h = pd.DataFrame(Z.healed(("Hill", 0, "2014-01-01", .05))).set_index("x")["戻る"]
e0 = B[B["i"] == 0].set_index("x")["e"]
ok("終わった後の窓：見込みが下がるので、ずれは元より上がる", list(h.index) == ["2015-01", "2015-04", "2015-07"] and all(h[x] > e0[x] + 1e-3 for x in h.index) and h["2015-01"] > h["2015-04"] > h["2015-07"])


class Half(Line):
    seen = []

    def __init__(self, x, y):
        Half.seen.append(y.copy())
        super().__init__(x, y)


A.M.fit = Half
Z.healed(("Hill", 0, "2014-01-01", .05))
y0 = A.used("Hill", 0, "2015-04", "学ぶ")
ok("終わった後の窓：学ぶ行は、始まりから 365 日ぶんだけ下げる", np.array_equal(Half.seen[1], Z.lowered(y0[2], y0[0], A.row("Hill", "2014-01-01"), A.row("Hill", "2015-01-01"), 1000.0, .05)) and not np.array_equal(Half.seen[1], A.fall(y0[2], y0[0], A.row("Hill", "2014-01-01"), 1000.0, .05)))
A.M.fit = Line
ok("学ぶ期間の途中で低下が終わるなら止まる", stops(Z.both_ends, ("Hill", 0, "2014-01-10", .05, [("2015-07", "前", 1.0)])))
A.SITES["Leap"] = {**A.SITES["Hill"], "watch": ("2020-01", "2022-01")}                                          # 学ぶ 12 か月が 366 日になる窓（2020 年）を含む
pair = [(site, d, x) for site, z in (("Hill", "2014-01-01"), ("Leap", "2020-01-01")) for d in (str(np.datetime64(z) + n) for n in range(731)) for x, k in A.near(site, d) if k == "前"]
ok("学ぶ期間の途中で低下が終わる窓は、関わる窓に無い（うるう年も）", len(pair) > 1000 and any(s == "Leap" and d == "2020-01-02" and x == "2021-01" for s, d, x in pair) and all(np.datetime64(d) + 365 >= A.day(np.datetime64(x, "M")) for _, d, x in pair))
del A.SITES["Leap"]
ok("外した：その風車の低下を入れない時のずれ（始まりより後に終わる窓の全部）", [(r["番"], r["x"]) for r in Z.without((7, {"site": "Hill", "i": 2, "日": "2014-05-20"}))] == [(7, x) for x in X if A.day(np.datetime64(x, "M") + 6) > np.datetime64("2014-05-20")] and all(abs(r["e"] - B[(B["i"] == 2) & (B["x"] == r["x"])]["e"].iloc[0]) < 1e-12 for r in Z.without((7, {"site": "Hill", "i": 2, "日": "2014-05-20"}))))

ok("続く低下の残りの窓：学ぶ 12 か月の全部が低下の後・関わる窓とつながり、間も重なりも無い", Z.rest("Hill", "2014-04-01") == ["2015-04", "2015-07"] and Z.rest("Hill", "2014-04-02") == ["2015-07"] and all([x for x, _ in A.near("Hill", d)] + Z.rest("Hill", d) == [x for x in X if A.day(np.datetime64(x, "M") + 6) > np.datetime64(d)] for d in ("2014-01-01", "2014-01-10", "2014-04-01", "2014-06-30", "2015-03-03")))
some = [{"site": "Hill", "i": 2, "日": "2014-05-20"}]
tight, near2 = {"Hill": pd.Series([.01] * 4)}, {(0, x): float(B[(B["i"] == 2) & (B["x"] == x)]["e"].iloc[0]) for x, _ in A.near("Hill", "2014-05-20")}
shift = lambda v: {k: e + v for k, e in near2.items()}
edge = {"Hill": pd.Series([-e for e in [near2[0, "2014-07"] + 1e-5] * 4])}
ok("何も入れない時：丸めの違いは通し、0.1 ポイントを超える違い・値なし・鳴ったかの違いで止まる", abs(Z.back_to(shift(5e-4), some, B, tight) - 5e-4) < 1e-9 and stops(Z.back_to, shift(2e-3), some, B, tight) and stops(Z.back_to, shift(np.nan), some, B, tight) and stops(Z.back_to, shift(5e-4), some, B, edge))

par = subprocess.run([sys.executable, "-I", os.path.join(HERE, "222_段階74の直し.py"), "並列", tmp.name], capture_output=True, text=True)
ok("並列：本物の 5 つの関数が、本物の並列を通る", par.stdout.strip() == "並列 ['both_ends', 'both_ends', 'healed', 'healed', 'lasting', 'lasting', 'follow', 'follow', 'without', 'without', 'follow']")

# ---- 計算し直す組と、拾えたのまとめ
lims = {"Hill": pd.Series([.01] * 4)}
B2 = B.assign(e=np.where((B["i"] == 1) & (B["x"] == "2014-10"), -.05, 0.0))
W = pd.DataFrame([{"site": "Hill", "i": i, "日": d, "年": .5, "低下": .03, "x": x, "窓": k, "e": e, "新しく": h} for i, d, x, k, e, h in (
    (0, "2014-01-10", "2014-01", "途中", 0.0, False), (0, "2014-01-10", "2014-04", "前", -.02, True),          # 早く鳴った：計算し直さない
    (2, "2014-01-10", "2014-01", "途中", 0.0, False), (2, "2014-01-10", "2014-04", "前", 0.0, False), (2, "2014-01-10", "2014-07", "前", 0.0, False), (2, "2014-01-10", "2014-10", "前", -.02, True),   # 365 日を越える窓で初めて鳴った
    (3, "2014-01-10", "2014-01", "途中", 0.0, False),                                                          # 拾えなかった：戻る低下でも拾えない
    (1, "2014-09-20", "2014-04", "途中", -.02, True))])                                                        # 元から鳴る風車：全部やり直す
J = {(j[1], j[2]): [w[0] for w in j[4]] for j in Z.plan(B2, W, lims)}
ok("計算し直す組：元から鳴る風車は全部の窓・遅く鳴った組はその窓から後", J == {(2, "2014-01-10"): ["2014-10", "2015-01"], (1, "2014-09-20"): [x for x, _ in A.near("Hill", "2014-09-20")]})
D = pd.DataFrame([{"site": "Hill", "i": i, "日": d, "低下": .03, "x": x, "続く": a, "戻る": b} for i, d, x, a, b in
                  [(2, "2014-01-10", "2014-10", -.02, -.005), (2, "2014-01-10", "2015-01", -.02, -.001)] + [(1, "2014-09-20", x, -.02 if x in ("2014-07", "2014-10") else 0.0, -.02 if x in ("2014-04", "2014-10") else 0.0) for x in J[1, "2014-09-20"]]])
Q = pd.DataFrame([{"site": "Hill", "i": i, "低下": .03, "x": x, "続く": 0.0} for i in range(4) for x in X])
tail = lambda rows: pd.DataFrame(rows, columns=["site", "i", "日", "低下", "x", "戻る"])
L = tail([("Hill", i, "2014-01-10", .03, x, 0.0) for i in (2, 3) for x in Z.after("Hill", "2014-01-10")])    # 元から鳴らず、関わる窓でまだ拾えていない組だけ。2014-09-20 の後には、終わった後の窓が無い
F, G = Z.found(W, D, L, Q, B2, lims, "続く"), Z.found(W, D, L, Q, B2, lims, "戻る")
ok("拾えた（続く）：早い組・遅い組は拾える、元の警報につながる組は拾えない", {k[1]: v for k, v in F.items()} == {0: True, 2: True, 3: False, 1: False})
ok("拾えた（戻る）：遅い組は拾えなくなり、離れて鳴った組は拾える", {k[1]: v for k, v in G.items()} == {0: True, 2: False, 3: False, 1: True})
ok("計算し直した窓が足りなければ止まる", stops(Z.found, W, D[(D["x"] != "2014-10") | (D["i"] == 2)], L, Q, B2, lims, "続く"))
ok("元から鳴らない風車も、終わった後の窓で初めて鳴れば拾えた（戻る低下）", Z.found(W, D, L.assign(戻る=lambda q: np.where((q["i"] == 3) & (q["x"] == "2015-07"), -.02, 0.0)), Q, B2, lims, "戻る")["Hill", 3, "2014-01-10", .03] and not Z.found(W, D, L, Q, B2, lims, "戻る")["Hill", 3, "2014-01-10", .03])
ok("終わった後の窓：まだ拾えていない組で足りない・もう拾えた組に余計にある時は止まる", stops(Z.found, W, D, L.iloc[1:], Q, B2, lims, "戻る") and stops(Z.found, W, D, pd.concat([L, tail([("Hill", 0, "2014-01-10", .03, "2015-04", 0.0)])]), Q, B2, lims, "戻る"))
ok("まだ拾えていない組の見分け：関わる窓で鳴った組・計算し直して鳴った組を除く", Z.early(W, D, B2, lims) == {("Hill", 0, "2014-01-10", .03), ("Hill", 1, "2014-09-20", .03)})
ok("遅く初めて鳴った組の計算し直しが、丸ごと無い・一部だけ無い・余計にある時も止まる", stops(Z.found, W, D[D["i"] != 2], L, Q, B2, lims, "続く") and stops(Z.found, W, D[(D["x"] != "2015-01") | (D["i"] != 2)], L, Q, B2, lims, "続く") and stops(Z.found, W, pd.concat([D, D[D["i"] == 2].assign(i=0)]), L, Q, B2, lims, "続く"))
ok("見張れた年数：風車ごとに、拾えた日の長さを足す", Z.years(F, W)["Hill", .03] == [.5, 0.0, .5, 0.0])

# ---- 隠した試験
events = [{"組": 0, "site": "Hill", "i": 1, "日": "2014-09-20"}, {"組": 0, "site": "Hill", "i": 2, "日": "2014-01-10"}]
S = pd.concat([B2.assign(組=0)]).assign(e=lambda q: np.where((q["i"] == 1) & (q["x"] == "2014-07"), -.02, np.where((q["i"] == 2) & (q["x"] == "2014-04"), -.02, q["e"])))
H = pd.DataFrame([{"番": n, "x": x, "道": 0.0, "1 基だけ": (-.02 if (n, x) in ((0, "2014-04"), (1, "2014-04")) else (-.05 if (n, x) == (0, "2014-10") else 0.0))} for n, v in enumerate(events) for x, _ in A.near("Hill", v["日"])])
U = pd.DataFrame([{"番": n, "x": x} for n, v in enumerate(events) for x in [w for w, _ in A.near("Hill", v["日"])] + Z.rest("Hill", v["日"])]).assign(e=lambda q: np.where((q["番"] == 0) & (q["x"] == "2014-10"), -.05, 0.0))                      # 自分の低下を外すと、元の記録と同じ
ok("隠した試験：同じ定義で、一緒の時と 1 基だけの時を数える", Z.hidden(H, S, U, Q, B2, lims, events) == [(False, True, False), (True, True, False)])
ok("隠した試験：自分の低下を外しても鳴る警報は、拾えたに入れない", Z.hidden(H, S, U.assign(e=lambda q: np.where((q["番"] == 1) & (q["x"] == "2014-04"), -.02, q["e"])), Q, B2, lims, events) == [(False, True, False), (False, True, True)])
ok("隠した試験：自分の低下を外すと、後の方の窓で元の警報が出るなら、増えたとは数えない", Z.hidden(H, S, U.assign(e=lambda q: np.where((q["番"] == 1) & (q["x"] == "2015-07"), -.02, q["e"])), Q, B2, lims, events)[1] == (False, True, True))
late2 = Q.assign(続く=lambda q: np.where((q["i"] == 2) & (q["x"] == "2015-07"), -.02, 0.0))
ok("隠した試験：1 基だけの時も、学ぶ月の全部が後になる窓を見る", Z.hidden(H.assign(**{"1 基だけ": 0.0}), S, U, late2, B2, lims, events)[1] == (True, True, False) and Z.hidden(H.assign(**{"1 基だけ": 0.0}), S, U, Q, B2, lims, events)[1] == (True, False, False))
ok("隠した試験：自分の低下を外すと消える警報は、元の記録に無くても拾えた", Z.hidden(H, S, U.assign(e=0.0), Q, B2, lims, events)[0][0])
nan = lambda q, c: q.assign(**{c: lambda v: np.where(v.index == v.index[2], np.nan, v[c])})
ok("隠した試験：途中の窓に値が無ければ止まる", all(stops(Z.hidden, *a, Q, B2, lims, events) for a in ((nan(H, "道"), S, U), (nan(H, "1 基だけ"), S, U), (H, nan(S.reset_index(drop=True), "e"), U), (H, S, nan(U, "e")))))
ok("隠した試験：窓が足りなければ止まる", stops(Z.hidden, H, S, U.iloc[1:], Q, B2, lims, events) and stops(Z.hidden, H, S, U.iloc[:-1], Q, B2, lims, events) and stops(Z.hidden, H.iloc[1:], S, U, Q, B2, lims, events))

# 関わらない窓の、元からの警報も数に入れる（低下の始まりより前に終わる窓）
B3 = B.assign(e=np.where((B["i"] == 1) & (B["x"] == "2014-01"), -.05, 0.0))
day = "2014-09-20"
far = [x for x, _ in A.near("Hill", day)]
table = lambda when, xs, **c: pd.DataFrame([{"site": "Hill", "i": 1, "日": when, "低下": .03, "x": x, **{k: f(x) for k, f in c.items()}} for x in xs])
W3 = table(day, far, 年=lambda x: .5, 窓=lambda x: "", e=lambda x: 0.0, 新しく=lambda x: False)
D3 = table(day, far, 続く=lambda x: -.02 if x == "2014-10" else 0.0, 戻る=lambda x: 0.0)
ok("拾えた：関わらない窓の、元からの警報を忘れない", "2014-01" not in far + Z.after("Hill", day) and list(Z.found(W3, D3, L, Q, B3, lims, "続く").values()) == [True] and list(Z.found(W3, D3, L, Q, B3, lims, "戻る").values()) == [False])
one = [{"組": 0, "site": "Hill", "i": 1, "日": day}]
H3 = pd.DataFrame([{"番": 0, "x": x, "道": 0.0, "1 基だけ": -.02 if x == "2014-10" else 0.0} for x in far])
ok("隠した試験：1 基だけの時も、関わらない窓の元からの警報を忘れない", Z.hidden(H3, B3.assign(組=0), H3[["番", "x"]].assign(e=0.0), Q, B3, lims, one) == [(False, True, False)])
S3 = B3.assign(組=0, e=lambda q: np.where((q["i"] == 1) & (q["x"] == "2014-10"), -.02, q["e"]))
ok("隠した試験：その風車の低下を外した時も、関わらない窓の警報を忘れない", Z.hidden(H3, S3, H3[["番", "x"]].assign(e=0.0), Q, B3, lims, one) == [(True, True, False)] and Z.hidden(H3, S3, H3[["番", "x"]].assign(e=lambda q: np.where(q["x"] == "2014-04", -.02, 0.0)), Q, B3, lims, one) == [(True, True, False)])
# 低下が終わった後の窓にある、元からの警報
day = "2014-01-10"
B4, near4, aft = B.assign(e=np.where((B["i"] == 1) & (B["x"] == "2015-07"), -.05, 0.0)), [x for x, _ in A.near("Hill", day)], Z.after("Hill", day)
W4 = table(day, near4, 年=lambda x: .5, 窓=lambda x: "", e=lambda x: 0.0, 新しく=lambda x: False)
D4 = table(day, near4, 続く=lambda x: -.02 if x == "2014-01" else 0.0, 戻る=lambda x: -.02 if x == "2014-01" else 0.0)
late4 = lambda e: table(day, aft, 戻る=lambda x: e if x == "2015-07" else 0.0)
keep4 = lambda e: Q.assign(続く=lambda q: np.where((q['i'] == 1) & (q['x'] == '2015-07'), e, 0.0))
one4 = lambda e, kind, far=-.05: list(Z.found(W4, D4, late4(e), keep4(far), B4, lims, kind).values())
ok("拾えた：終わった後の窓で元からの警報が消えれば、数は増えない（戻る低下だけ）", aft == ["2015-04", "2015-07"] and one4(-.05, "戻る") == [True] and one4(0.0, "戻る") == [False] and one4(0.0, "続く") == [True])
ok("拾えた：続く低下で、学ぶ月の全部が後になる窓の元からの警報が消えれば、数は増えない", one4(-.05, "続く", 0.0) == [False] and one4(-.05, "戻る", 0.0) == [True])
W5 = W4.assign(i=3)
L5 = tail([("Hill", 3, "2014-01-10", .03, x, 0.0) for x in Z.after("Hill", "2014-01-10")])
ok("拾えた：元から鳴らない風車も、学ぶ月の全部が後になる窓で初めて鳴れば拾えた（続く低下だけ）", [list(Z.found(W5, D4.iloc[:0], L5, Q.assign(続く=lambda q: np.where((q["i"] == 3) & (q["x"] == x), -.02, 0.0)), B4, lims, kind).values())[0] for x, kind in (("2015-07", "続く"), ("2015-07", "戻る"), ("2015-01", "続く"))] == [True, False, False])
ok("拾えた：終わった後の窓が足りなければ止まる", stops(Z.found, W4, D4, late4(0.0).iloc[1:], Q, B4, lims, "戻る"))

# ---- 総当たり：記録そのものに低下を入れて、全部の窓で元の手順（218 の plain）を流した答えと、窓を選んで計算した答えが同じか
P2, day_ = P.astype(float).copy(), lambda d: A.row("Hill", d)                                                     # 風車 1 と 3 は、もともと何か月か下がっていて、元から鳴る
P2[day_("2014-10-01"):day_("2015-01-01"), 1] *= .96
P2[day_("2015-07-01"):day_("2015-10-01"), 3] *= .95
limt, tmp2 = {"Hill": pd.Series([.013] * 4)}, tempfile.TemporaryDirectory()
A.write(tmp2.name, "Hill", P2, np.ones((N, 4), bool), np.full(N, 200.0))
A.start(tmp2.name)
B = pd.DataFrame([A.plain(("Hill", i, x)) for i in range(4) for x in X])
base = {i: {x: (e, f, float(limt["Hill"][i])) for x, e, f in zip(v["x"], v["e"], v["見込み"])} for i, v in B.groupby("i")}
taus = [str(np.datetime64("2014-01") + k) + d for k, d in ((0, "-01"), (2, "-17"), (4, "-30"), (7, "-02"), (9, "-25"), (12, "-11"), (15, "-01"), (20, "-15"))]
Wt = pd.DataFrame([r for i in range(4) for r in A.when(("Hill", i, [(d, .1) for d in taus], base[i]))])
Dt = pd.DataFrame([r for j in Z.plan(B, Wt, limt) for r in Z.both_ends(j)])
done = Z.early(Wt, Dt, B, limt)
Lt = pd.DataFrame([r for i in range(4) for d in taus for drop in A.DROPS if i in (1, 3) or ("Hill", i, d, drop) not in done for r in Z.healed(("Hill", i, d, drop))])
Qt = pd.DataFrame([r for i in range(4) for x in Z.rest("Hill", "2014-01-01") for r in Z.lasting(("Hill", i, x))])
mine = {k: Z.found(Wt, Dt, Lt, Qt, B, limt, k) for k in ("続く", "戻る")}
t0, brute = np.arange(N), {}
for i in range(4):
    for d in taus:
        for drop in A.DROPS:
            for k in mine:
                a = A.row("Hill", d)
                own = P2.copy()
                own[:, i] = Z.lowered(own[:, i], t0, a, a + 365 * 144 if k == "戻る" else 10 ** 9, 1000.0, drop)
                A.used.cache_clear()
                A.G["Hill", "own"] = own
                rings = {x for x in X if A.plain(("Hill", i, x))["e"] < -limt["Hill"][i]}
                brute[k, i, d, drop] = C.merge([(i, x) for x in rings]) > C.merge([(i, x) for x, (e, _, t) in base[i].items() if e < -t])
A.start(tmp.name)
diff = [q for q, v in brute.items() if mine[q[0]]["Hill", q[1], q[2], q[3]] != v]
print("総当たりと違う", diff[:8], "・拾えた", {(g, k): [sum(v for q, v in brute.items() if q[1] in g and q[0] == k), 48] for g in ((0, 2), (1, 3)) for k in mine}, "元の警報", {i: [x for x, (e, _, t) in base[i].items() if e < -t] for i in base})
ok("総当たり（192 通り）と同じ。元から鳴る風車・鳴らない風車の両方で、拾えたと拾えないの両方がある", len(brute) == 192 and not diff and all(0 < sum(v for q, v in brute.items() if q[1] in g and q[0] == k) < sum(q[1] in g and q[0] == k for q in brute) for g in ((0, 2), (1, 3)) for k in mine))

# ---- 上限と感度
main = lambda k, S: C.bound(k, S)["上限（1 基 1 年あたり）"]
big = 10 ** 7
ok("揺れ：比が粗いほど大きい", Z.shaky(9, [[1.0] * 100], [2, 1, 0]) > Z.shaky(9, [[1.0] * 100], [2 * big, big, 0]) * 1.05)
ok("揺れ：揺れが無ければ、2 つの式の大きい方と同じ", abs(Z.shaky(9, [[1.0] * 100], [big, 0, 0]) / main(9, [1.0] * 100) - 1) < 1e-3)
ok("揺れ：比＝（両方＋増えた）÷（両方＋失った）・1 より大きくしない", abs(Z.shaky(9, [[1.0] * 100], [6 * big, 2 * big, 0]) / main(9, [.75] * 100) - 1) < 1e-3 and abs(Z.shaky(9, [[1.0] * 100], [6 * big, 3 * big, big]) / main(9, [7 / 9] * 100) - 1) < 1e-3 and abs(Z.shaky(9, [[1.0] * 100], [6 * big, 0, big]) / main(9, [1.0] * 100) - 1) < 1e-3)
ok("揺れ：年数がばらつくと、大きくなる", Z.shaky(9, [[0.0, 2.0] * 50], [big, 0, 0]) > main(9, [0.0, 2.0] * 50) * 1.005)
ok("2 つの確率：式どおり", abs(Z.tails(4, np.array([[1.0, 2.0, 3.0]]), .7)[1][0] - C.at_most(4, [1.0, 2.0, 3.0], .7)) < 1e-12 and abs(Z.tails(4, np.array([[1.0, 2.0, 3.0]]), .7)[0][0] - Z.poisson.cdf(4, 4.2)) < 1e-12)
a, b = Z.blinded_by_real(9, [[2.0] * 100], [.7])
at = lambda v: max(C.at_most(9, [2.0 * max(0, 1 - v * .3)] * 100, v), Z.poisson.cdf(9, 200 * v * max(0, 1 - v * .3)))
ok("見逃した低下の後を除く近似式：両端で 5%・間は 5% より小さく・外は大きい", abs(at(a) - .05) < 1e-9 and abs(at(b) - .05) < 1e-9 and a > main(9, [2.0] * 100) and b < 1 / .3 and all(at(v) < .05 for v in np.linspace(a * 1.001, b * .999, 50)) and at(a * .99) > .05 and at(b * 1.01) > .05)
ok("見逃した低下の後を除く近似式：全部拾えるなら、主と同じで、上の端は無い", abs(Z.blinded_by_real(9, [[2.0] * 100], [1.0])[0] / main(9, [2.0] * 100) - 1) < 1e-9 and Z.blinded_by_real(9, [[2.0] * 100], [1.0])[1] is None)
ok("見逃した低下の後を除く近似式：見張れた年数が少なすぎれば、出さない", Z.blinded_by_real(9, [[.5, .5]], [.1]) is None)
v = Z.once(1, [1.0, 2.0, 0.0])
few = lambda p: (1 - p[0]) * (1 - p[1]) + p[0] * (1 - p[1]) + p[1] * (1 - p[0])
ok("1 基は何回でも 1 件：鳴る風車の数の式で、大きい方が 5%", abs(max(few([1 - np.exp(-v), 1 - np.exp(-2 * v)]), few([v / (1 + v), 2 * v / (1 + 2 * v)])) - .05) < 1e-9 and v > main(1, [1.0, 2.0]))
ok("1 基は何回でも 1 件：風車の数が足りなければ、出さない", Z.once(2, [1.0, 2.0, 0.0]) is None)

# ---- 見積もり 2（2 段の上限）
q = Z.two_step(7, 91, 101)
seen = 1 - C.beta.ppf(.975, 11, 91) / (1 - q)
ok("2 段の上限：見張れる割合の下の端で、鳴った数以下になる確率が 2.5%", abs(Z.binom.cdf(7, 101, q * seen) - .025) < 1e-9 and q > C.share(7, 91))
ok("2 段の上限：上限から半分までは、どの割合も捨てられる", all(Z.binom.cdf(7, 101, v * (1 - C.beta.ppf(.975, 11, 91) / (1 - v))) < .025 for v in np.arange(q + 1e-3, .5, .01)))
ok("2 段の上限：見張れていない風車が多い・風車が少ないと、出さない", Z.two_step(0, 0, 5) is None and Z.two_step(3, 3, 5) is None and Z.two_step(4, 46, 101) is None and Z.two_step(0, 101, 101) < .05)


def cover(fix, q0, n, sd, gap, runs=4000):
    """作り物の世界：背景のずれ N(0, sd)・閾値 −2・低下 gap。(本当の割合 q0 を捨てなかった割合, 数値を出せた割合)。値なし＝半分までのどこかを捨てられない＝捨てていない"""
    g, r, memo = np.random.default_rng(11), [], {}
    for _ in range(runs):
        u, real = g.normal(0, sd, n), g.random(n) < q0
        e = u - gap * real
        key = int((e < -2).sum()), int((e - gap < -2).sum()), n
        if key not in memo:
            memo[key] = fix(*key)
        r.append(memo[key])
    return sum(v is None or v >= q0 for v in r) / runs, sum(v is not None for v in r) / runs


worlds = [(q0, n, sd, gap) for q0 in (.1, .3, .5) for n, sd, gap in ((60, .8, 2.0), (101, .8, 3.0), (101, .8, 4.0), (101, 1.2, 2.5))]
new = {w: cover(Z.two_step, *w) for w in worlds}
old = {w: cover(lambda m, N, total: C.share(m, N), *w)[0] for w in worlds}
for w in worlds:
    print("作り物の世界（割合・風車・背景・低下）", w, "直した式：捨てなかった %.3f・数値を出せた %.3f／先に決めた式 %.3f" % (*new[w], old[w]))
ok("2 段の上限：作り物の世界 12 個の全部で、本当の割合を 95% 以上で捨てない", min(v for v, _ in new.values()) >= .95 and min(old.values()) < .93)
ok("2 段の上限：その中に、数値を 9 割以上で出せた世界がある（値なしばかりで合格にしない）", sum(v > .9 for (w, (_, v)) in new.items() if w[0] < .5) >= 2)
T = {"見積もり 2：ゆっくりした低下": {"組": {"風車": {"Hill": 10}, "鳴った風車": {"Hill": 1}, "低下の速さごと": {"年 1%": {"見張れている風車": {"Hill": 8}}}}}}
ok("見積もり 2 のまとめ：直した数と前の数を並べる", Z.slow(T)["組"]["年 1%"]["4 か所［直した・前］"] == [Z.two_step(1, 8, 10), C.share(1, 8)])

for name, v in R:
    print("通過" if v else "失敗", name)
print(f"\n{sum(v for _, v in R)}/{len(R)}")
raise SystemExit(not all(v for _, v in R))
