"""249 と 250 の試験（作り物のデータだけ）。使い方：.venv/bin/python -I 実験/test_249_長さと大きさの面.py [コードのあるフォルダ]"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))


def load(name, f):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, f))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


W5 = load("m255", "255_作り物の世界から読む上限.py")
W = W5.W
F = W.F
A, C, Z = F.A, F.C, F.Z
R = []
ok = lambda name, v: R.append((name, bool(v)))


def stops(f, *a):
    try:
        f(*a)
    except SystemExit:
        return True
    return False


REAL = {k: dict(v) for k, v in A.SITES.items()}
A.SITES.clear()
A.SITES["Hill"] = {"T": ["a", "b", "c", "d"], "rated": 1000.0, "first": "2013-01-01", "design": ("2012-01", "2014-01"), "watch": ("2014-01", "2016-07"), "every": 1}
X = A.windows("Hill")
D = lambda v: np.datetime64(v, "D")
ok("升目は 16・新しい 10 と、公開した 1 つを計算する", len({(L, d) for L in F.LENGTHS for d in F.SIZES}) == 16 and len(F.CELLS) == 11 and F.CHECK in F.KNOWN and set(F.CELLS) - {F.CHECK} == {(91, .02), (91, .03), (91, .05), (91, .1), (182, .02), (182, .03), (182, .05), (182, .1), (365, .1), (0, .1)})

# ---- 影響を受ける窓：日を 1 日ずつ数えたものと照らす
def slow(tau, L):
    out, t = [], D(tau)
    low = {t + k for k in range(L or 3000)}
    for x in X:
        m = np.datetime64(x, "M")
        days = lambda a, z: {A.day(a) + k for k in range(int((A.day(z) - A.day(a)).astype(int)))}
        learn, comp = days(m - 12, m) & low, days(m, m + 6) & low
        if learn or comp:
            out.append((x, "後" if not comp else "前" if learn else "途中"))
    return out


some = [str(D("2014-01-01") + k) for k in range(0, 880, 37)] + ["2014-01-01", "2014-04-01", "2014-03-31", "2015-01-01"]
ok("影響を受ける窓と、その種類が、1 日ずつ数えたものと同じ", all(F.touched("Hill", t, L) == slow(t, L) for t in some for L in F.LENGTHS))
ok("91 日では、低下が終わった後の窓が 3 つ以上ある", sum(k == "後" for _, k in F.touched("Hill", "2014-02-10", 91)) >= 3 and not any(k == "後" for _, k in F.touched("Hill", "2014-02-10", 0)))

# ---- ずれ：段階 74 の部品と同じ値に戻るか・記録そのものに低下を入れて全部の窓を計算したものと同じか
N = int((D("2017-01-01") - D("2013-01-01")).astype(int)) * 144
rg = np.random.default_rng(5)
base = np.clip(500 + 420 * np.sin(np.arange(N) / 300.0) + rg.normal(0, 60, N), 5, 1000)
P = np.clip(base[:, None] * (1 + rg.normal(0, .01, (N, 4))), 5, 1000).astype(np.float32)
a, z = (int((D(v) - D("2013-01-01")).astype(int)) * 144 for v in ("2015-01-01", "2015-07-01"))
P[a:z, 1] = np.where(P[a:z, 1] < 970, P[a:z, 1] * .97, P[a:z, 1])                                      # 風車 b は、元から鳴る


class Line:
    def __init__(self, x, y):
        self.c = float((x[:, -1] * y).sum() / (x[:, -1] ** 2).sum())

    def predict(self, x):
        return self.c * x[:, -1]


A.M.fit = Line
tmp = tempfile.TemporaryDirectory()
use, wind = np.ones((N, 4), bool), np.full(N, 200.0)
A.write(tmp.name, "Hill", P, use, wind)
F.begin(tmp.name)
B = pd.DataFrame([A.plain(("Hill", i, x)) for i in range(4) for x in X])
f0 = {("Hill", i): {} for i in range(4)}
for i, x, f in B[["i", "x", "見込み"]].itertuples(index=False):
    f0["Hill", i][x] = f
lims = {"Hill": pd.Series([.012] * 4)}
bell = {("Hill", i): {x for x, e in B[B["i"] == i][["x", "e"]].itertuples(index=False) if e < -.012} for i in range(4)}
ok("作り物：風車 b だけが元から鳴る", [bool(bell["Hill", i]) for i in range(4)] == [False, True, False, False])
t0 = "2014-02-10"
old = pd.DataFrame(Z.healed(("Hill", 0, "2014-02-10", .05))).set_index("x")["戻る"]
ok("365 日：段階 74 の、終わった後の窓の値と同じ", [x for x, k in F.touched("Hill", t0, 365) if k == "後"] == list(old.index) and len(old) and all(abs(F.shift("Hill", 0, x, "後", t0, 365, .05, None) - old[x]) < 1e-12 for x in old.index))
near = [(x, k, f0["Hill", 0][x]) for x, k in A.near("Hill", t0)]
old = pd.DataFrame(Z.both_ends(("Hill", 0, t0, .05, near))).set_index("x")
ok("365 日と続く低下：段階 74 の、関わる窓の値と同じ", all(abs(F.shift("Hill", 0, x, k, t0, L, .05, f) - old[c][x]) < 1e-12 for L, c in ((365, "戻る"), (0, "続く")) for x, k, f in near))
A.DROPS = (.05,)
ok("続く低下：学ぶ月の全部が低下の後の窓も、段階 74 と同じ・2 度目も同じ値", all(abs(F.shift("Hill", 0, x, "前", t0, 0, .05, None) - Z.lasting(("Hill", 0, x))[0]["続く"]) < 1e-12 for x in Z.rest("Hill", t0) for _ in range(2)) and len(Z.rest("Hill", t0)) > 1 and F.WHOLE)

A.DROPS = (.02, .05)
ok("続く低下：使い回す値は、低下の大きさごとに別", all(abs(F.shift("Hill", 0, x, "前", t0, 0, d, None) - next(v["続く"] for v in Z.lasting(("Hill", 0, x)) if v["低下"] == d)) < 1e-12 for x in Z.rest("Hill", t0) for d in (.05, .02, .05)))


REF = [np.median(np.delete(P.astype(float), i, 1), 1) for i in range(4)]                             # 総当たりの物差し（窓ごとに計算し直さない）


def brute(i, tau, L, drop):
    """低下を記録に入れて、窓を選ばずに全部の窓を計算する"""
    own, t, s = P.astype(float).copy(), np.arange(N), int((D(tau) - D("2013-01-01")).astype(int)) * 144
    e = s + L * 144 if L else N
    hit = (t >= s) & (t < e) & (P[:, i] < 970)
    own[hit, i] *= 1 - drop
    out = {}
    for x in X:
        m = np.datetime64(x, "M")
        q = [int((A.day(v) - D("2013-01-01")).astype(int)) * 144 for v in (m - 12, m, m + 6)]
        ref = REF[i]
        c = (ref[q[0]:q[1]] * own[q[0]:q[1], i]).sum() / (ref[q[0]:q[1]] ** 2).sum()
        out[x] = own[q[1]:q[2], i].sum() / (c * ref[q[1]:q[2]].sum()) - 1
    return out


def count(marks):
    b = [x in marks for x in X]
    return sum(v and not (k and b[k - 1]) for k, v in enumerate(b))


cells, year = F.CELLS, {("Hill", i, t): w for i, t, w in A.days("Hill")}
F.CHUNK = 29                                                                # 30 日を 29 日ずつに分けると、1 日だけの組ができる
jobs = F.jobs_of(lims, bell, f0, tmp.name)
ok("配る組：風車とくじの日が 1 回ずつ・元から鳴る風車の印", sorted((j[3], t) for j in jobs for t, _ in j[4]) == sorted((i, t) for i, t, _ in A.days("Hill")) and all(j[8] == (j[3] == 1) for j in jobs) and [j[0] for j in jobs] == list(range(len(jobs))))
for j in jobs:
    F.scan(j)
T = pd.concat([pd.read_csv(j[1], dtype={"x": str, "日": str}) for j in jobs], ignore_index=True)
A2 = F.found(T, bell)
F.full_set(A2)
pick = [k for n, k in enumerate(A2) if k[1] == 1 or n % 9 == 0]
bad, wide, mid = 0, 0, 0
val = {k: v for k, v in zip(T[["i", "日", "長さ", "低下", "x"]].itertuples(index=False, name=None), T["e"])}
for s, i, tau, L, d in pick:
    e = brute(i, tau, L, d)
    want = count({x for x, v in e.items() if v < -.012}) > count(bell[s, i])
    mine = [abs(val[i, tau, L, d, x] - v) for x, v in e.items() if (i, tau, L, d, x) in val]
    bad += want != A2[s, i, tau, L, d]
    wide += max(mine) > 1e-6                                                # 作り物は中央値の列（32 ビット）で学ぶので、丸めの分だけ違う
    mid += sum(D(tau) + L < A.day(np.datetime64(x, "M")) for x, k in F.touched(s, tau, L) if L and k != "途中")
ok(f"総当たり：{len(pick)} 例の答えと、計算した窓のずれが同じ（学ぶ月の途中で低下が終わる窓 {mid} を含む）", bad == 0 and wide == 0 and len(pick) > 400 and mid > 300)
ok("総当たり：元から鳴る風車で、拾えた例と拾えない例の両方がある", {A2[k] for k in pick if k[1] == 1} == {True, False} and any(k[1] == 1 and k[3] == 91 and A2[k] for k in pick))
tail = T[(T["i"] == 1) & (T["窓"] == "後")]
ok("元から鳴る風車だけ、低下が終わった後の窓も計算する", len(tail) and not len(T[(T["i"] != 1) & (T["窓"] == "後")]))
ok("学ぶ月の途中で低下が終わる窓の数", F.inside(T) == sum(D(t) + L < A.day(np.datetime64(x, "M")) for t, L, x, k in T[["日", "長さ", "x", "窓"]].itertuples(index=False) if L and k != "途中") > 0)

# ---- 拾えたか：決まりのとおりに過不足があれば止まる
k0 = next(k for k, v in A2.items() if v and k[1] == 0 and len(T[(T["i"] == 0) & (T["日"] == k[2]) & (T["長さ"] == k[3]) & (T["低下"] == k[4])]) > 1)
k1 = next(k for k, v in A2.items() if not v and k[1] == 0 and k[3] == 91)
k2 = next(k for k in A2 if k[1] == 1 and k[3] == 91)
at = lambda k: (T["i"] == k[1]) & (T["日"] == k[2]) & (T["長さ"] == k[3]) & (T["低下"] == k[4])
drop = lambda k, n: T.drop(T[at(k)].index[n])
ok("窓が 1 つ足りなければ止まる（鳴った組の前・鳴らない組・元から鳴る風車）", all(stops(F.found, drop(k, 0), bell) for k in (k0, k1, k2)) and stops(F.found, drop(k2, -1), bell))
extra = T[at(k0)].iloc[[-1]].assign(x="2015-10", 窓="前")
ok("鳴った後の窓が余計にあれば止まる", stops(F.found, pd.concat([T, extra], ignore_index=True), bell))
ok("値の無い窓があれば止まる", stops(F.found, T.assign(e=np.where(T.index == T[at(k1)].index[0], np.nan, T["e"])), bell))
ok("組が 1 つ足りなければ止まる", stops(F.full_set, {k: v for k, v in A2.items() if k != k1}) and stops(F.full_set, {**A2, ("Hill", 0, "2020-01-01", 91, .1): True}))
rest = F.skipped(T, bell, A2)
ok("みなした窓：まだ拾えていない、元から鳴らない風車の、低下が終わった後の窓の全部", rest == sorted((s, i, t, L, d, x, "後") for (s, i, t, L, d), v in A2.items() if not v and i != 1 and (L, d) != F.CHECK for x, k in F.touched(s, t, L) if k == "後") and len(rest) > 100)
ok("みなした窓：1 つも拾えていない時も、公開した升目は入れない", F.skipped(T, bell, {k: False for k in A2}) == sorted((*k, x, "後") for k in A2 if k[1] != 1 and k[3:] != F.CHECK for x, c in F.touched(*k[:1], *k[2:4]) if c == "後") and any(k[3:] == F.CHECK and any(c == "後" for _, c in F.touched("Hill", k[2], 365)) for k in A2 if k[1] != 1))
E = pd.DataFrame([(*r, 0.0, False) for r in rest], columns=["site", "i", "日", "長さ", "低下", "x", "窓", "e", "鳴る"])
ok("みなしをやめた時：全部の窓が鳴らなければ、答えは同じ", F.found(T, bell, E) == A2)
hit = E.assign(鳴る=E.index == 5)
ok("みなしをやめた時：1 つ鳴れば、その組だけ拾えた", [k for k, v in F.found(T, bell, hit).items() if v != A2[k]] == [tuple(E.iloc[5][["site", "i", "日", "長さ", "低下"]])])
ok("みなしをやめた時：窓が足りなければ止まる", stops(F.found, T, bell, E.drop(3)))
one = F.single(("Hill", 0, rest[0][2], rest[0][3], rest[0][4], rest[0][5], "後", None, .012))
ok("くじの窓 1 つの計算：総当たりの値と同じ", abs(one[7] - brute(rest[0][1], *rest[0][2:5])[rest[0][5]]) < 1e-6 if rest[0][1] == 0 else False)

# ---- 升目のまとめ
Z.LAND = ("Hill",)
hits = {k[:3]: v for k, v in A2.items() if k[3:] == (365, .10)}
v = F.cell(hits, year, {"Hill": 3}, {"Hill": 1}, .971, [67, 2, 0])
S = [sum(year[k] for k, h in hits.items() if h and k[1] == i) for i in range(4)]
b = v["上限"]["4 か所"]
ok("升目：拾えた割合・有効年数・上限が、段階 74 の部品と同じ", abs(v["拾えた割合"]["4 か所"] - sum(S) / sum(year.values())) < 1e-12 and b["上限（1 基 1 年あたり）"] == C.bound(3, S, .971)["上限（1 基 1 年あたり）"] and b["1 基に何回起きても警報は 1 件"] == Z.once(1, [y * .971 for y in S]))
ok("升目：比を掛けない時の値は、比を掛けた時より小さい", b["比を掛けない時の上限"] == C.bound(3, S)["上限（1 基 1 年あたり）"] < b["上限（1 基 1 年あたり）"])
none = F.cell({k: False for k in hits}, year, {"Hill": 3}, {"Hill": 1}, .971, [67, 2, 0])["上限"]["4 か所"]
ok("升目：1 つも拾えなければ、上限は値なし・何も言えない。1 を越えても何も言えない", none["上限（1 基 1 年あたり）"] is None and none["ほとんど何も言えない"] and b["ほとんど何も言えない"] == (b["上限（1 基 1 年あたり）"] > 1) and v["1 日も拾えない風車"]["Hill"] == sum(y == 0 for y in S))
few = F.cell({(s, i, t): True for s, i, t in hits}, {k: 5.0 for k in year}, {"Hill": 1}, {"Hill": 1}, 1.0, [67, 2, 0])["上限"]["4 か所"]
ok("升目：上限が 1 より小さければ、「何も言えない」を付けない", few["上限（1 基 1 年あたり）"] < 1 and not few["ほとんど何も言えない"])
cut = {L: F.cut_off(L)["Hill"] for L in F.LENGTHS}
end = A.day(np.datetime64(X[-1], "M") + 6)
ok("切れた割合：記録の終わりまでは 1・長いほど大きい・91 日は手で数えた値", cut[0] == 1 and cut[91] < cut[182] < cut[365] < 1 and abs(cut[91] - sum(w for (_, _, t), w in year.items() if D(t) + 91 > end) / sum(year.values())) < 1e-12)
flat = {f"{d * 100:g}%・{L or '終わりまで'}": {"拾えた割合": {"Hill": n + 10 * m}} for m, d in enumerate(F.SIZES) for n, L in enumerate(F.LENGTHS)}
flat["3%・182"]["拾えた割合"]["Hill"] = 9.5
ok("例外の一覧：逆になった隣の組だけを、差をつけて出す", F.order(flat) == [["Hill", "3%・91", "3%・182", -50.0]] and F.order({**flat, "3%・182": {"拾えた割合": {"Hill": 11}}, "10%・91": {"拾えた割合": {"Hill": 19.5}}}) == [["Hill", "5%・91", "10%・91", -50.0]] and F.order({k: {"拾えた割合": {"Hill": .5}} for k in flat}) == [])
F.begin(tmp.name)
ok("始める時に、前の値を捨てる", not F.WHOLE and F.used.cache_info().currsize == 0)

# ---- 札（5c 節）
P5 = [(.1, .50), (.2, .20), (.4, .04), (.8, .01), (1.6, 0.0)]
ok("世界から読んだ上限：その率から上が全部 5% 以下になる、いちばん低い率", F.world_limit(P5) == .4 and F.world_limit([(.1, .05), (.2, .05)]) == .1 and F.world_limit([(.1, .01), (.2, .06), (.4, .01)]) == .4 and F.world_limit([(.1, .01), (.2, .06)]) is None)
ok("札：上限より上が全部 5% 以下なら上限・間の率は対数で取る", F.tag(P5, .4) == {"札": "上限", "境目": False, "いちばん高い割合": .04} and F.tag(P5, 2 ** .5 * .2)["札"] == "参考" and abs(F.tag(P5, 2 ** .5 * .2)["いちばん高い割合"] - .12) < 1e-12)
ok("札：5〜6% は上限で境目・6% ちょうども・越えれば参考", F.tag([(.1, .055), (1, 0)], .1) == {"札": "上限", "境目": True, "いちばん高い割合": .055} and F.tag([(.1, .06), (1, 0)], .1)["札"] == "上限" and F.tag([(.1, .061), (1, 0)], .1)["札"] == "参考" and not F.tag([(.1, .05), (1, 0)], .1)["境目"])
ok("札：高い率で割合が戻れば参考", F.tag([(.1, .02), (1, .30), (10, .01)], .1)["札"] == "参考" and F.tag([(.1, .02), (1, .30), (10, .01)], 2)["札"] == "参考" and F.tag([(.1, .02), (1, .30), (10, .01)], 10)["札"] == "上限")
ok("札：上限の値が無いか、表の外なら、値なし", F.tag(P5, None)["札"] == F.tag(P5, 1.7)["札"] == "値なし")
V5 = {"場合": [{"長さ": 91, "低下": .03, "率": r, "率の形": k, "4 か所": {"全部": p, "増えた分": p + .1}} for r, k, p in ((.2, "同じ", .3), (.1, "同じ", .5), (.2, "指数分布", .4), (.1, "指数分布", .45))] + [{"長さ": 0, "低下": .03, "率": .1, "率の形": "同じ", "4 か所": {"全部": .9, "増えた分": .9}}]}
ok("表の読み方：率の低い順・率の形の大きい方・升目と数え方を取り違えない", F.chance(V5, 91, .03, "4 か所", "全部") == [(.1, .5), (.2, .4)] and F.chance(V5, 91, .03, "4 か所", "増えた分") == [(.1, .6), (.2, .5)])

# ---- 並列（本物の関数）
par = subprocess.run([sys.executable, "-I", os.path.join(HERE, "249_長さと大きさの面.py"), "並列", tmp.name], capture_output=True, text=True)
ok("並列：本物の 2 つの関数が、本物の並列を通る", par.stdout.strip() == "並列 ['scan', 'scan', 'single', 'single']")

# ---- 250：作り物の世界
A.SITES.clear()
A.SITES.update(REAL)
m, e6, l0, months, end = W.frame("Hill")
ok("世界：Hill の窓は 9・くじは 30 か月・Kel は 15 と 48", len(m) == 9 and len(months) == 30 and end == 912 and sum(n for _, n in months) == end and (e6 - m)[0] == 181 and (m - l0)[0] == 365 and [len(W.frame("Kel")[q]) for q in (0, 3)] == [15, 48])
ok("覆う割合", np.allclose(W.cover(np.array([0, 50, 90, 200, -10]), np.array([10, 150, 95, 300, 0]), 0, 100), [.1, .5, .05, 0, 0]))
b3 = np.array([[1, 1, 0, 1], [0, 0, 0, 0], [1, 1, 1, 1], [0, 1, 0, 1]], bool)
ok("警報のまとめ方は、220 の merge と同じ", W.runs(b3).tolist() == [2, 0, 1, 2] == [C.merge([(0, str(np.datetime64("2020-01") + 3 * j)) for j in np.flatnonzero(r)]) for r in b3])
geo, L2 = {"Hill": W.frame("Hill")}, {"Hill": np.full(21, .02)}
quiet = {"Hill": np.zeros(21)}
q = [W.world(np.random.default_rng([1, n]), geo, L2, 365, .10, quiet) for n in range(60)]
ok("世界：低下が無い時、窓の約 1% が鳴り、10% は 85〜95% を拾える（残りは、終わり際に始まる日と、元から鳴る風車）", .005 < np.mean([v[5] for v in q]) / 189 < .015 and .85 < np.mean([v[2].sum() / v[4] for v in q]) < .95 and abs(q[0][4] - 21 * 912 / 365.25) < 1e-9)
q0 = [W.world(np.random.default_rng([1, n]), geo, L2, 365, 1e-9, quiet) for n in range(20)]
ok("世界：大きさが 0 に近ければ、拾えない", max(v[2].sum() for v in q0) < .2)
many = [W.world(np.random.default_rng([2, n]), geo, L2, 91, .10, {"Hill": np.full(21, .5)}) for n in range(60)]
ok("世界：低下を起こすと、警報が増える・鳴った風車の数は 21 まで", np.mean([v[0] for v in many]) > 10 * max(.1, np.mean([v[0] for v in q])) and max(v[1] for v in many) <= 21)
short, full = (np.mean([W.world(np.random.default_rng([3, n]), geo, L2, L, .03, quiet)[2].sum() for n in range(40)]) for L in (91, 365))
ok("世界：短い低下は拾いにくい", short < .7 * full)
c = W.case((365, .10, .25, "同じ", 60, {"Hill": np.full(21, .02), "Pen": np.full(14, .02), "Kel": np.full(6, .02)}, 1))
ok("世界：率 0.25 の時、上限は本当の率を、ほとんどの回で覆う・真ん中は 0.25 より大きい", c["値が出た"] == 60 and c["覆った"] >= 54 and .25 < c["上限の真ん中"] < 1 and c["1 件の上限：値が出た"] > 0)
busy = [W.world(np.random.default_rng([4, n]), geo, L2, 0, .10, {"Hill": np.full(21, 6.0)}) for n in range(30)]
ok("世界：下がりっぱなしなら、見込みも下がりを学ぶので、鳴るのは初めの 1 年ほどだけ", .2 < np.mean([v[5] for v in busy]) / 189 < .6)
G5, one = {s: W.frame(s) for s in ("Hill", "Ama")}, lambda r, n, L=365, d=.10: [W5.bells(np.random.default_rng([5, j]), {"Hill": W.frame("Hill"), "Ama": W.frame("Ama")}, {"Hill": np.full(21, .02), "Ama": np.full(60, .02)}, L, d, {"Hill": np.full(21, r), "Ama": np.full(60, r)}) for j in range(n)]
b0, b1 = one(0.0, 40), one(.3, 40)
ok("率の表：低下が無ければ、増えた分は 0・全部は窓の約 1%", all(v[1] == 0 for b in b0 for v in b.values()) and .5 < np.mean([b["Hill"][0] for b in b0]) < 4)
ok("率の表：増えた分は全部より小さく、250 の世界と同じくらい", all(v[1] <= v[0] for b in b1 for v in b.values()) and abs(np.mean([b["Hill"][0] for b in b1]) - np.mean([W.world(np.random.default_rng([6, n]), geo, L2, 365, .10, {"Hill": np.full(21, .3)})[0] for n in range(40)])) < 2.5)
ok("率の表：洋上は、定格より下の割合が小さいので、同じ低下でも鳴りにくい", np.mean([b["Ama"][1] / 60 / 3.75 for b in one(.3, 40, 365, .03)]) < .8 * np.mean([b["Hill"][1] / 21 / 2.5 for b in one(.3, 40, 365, .03)]))
same = lambda r, L: (np.mean([b["Hill"][0] for b in one(r, 60, L)]), np.mean([W.world(np.random.default_rng([7, n]), geo, L2, L, .10, {"Hill": np.full(21, r)})[0] for n in range(60)]))
far = lambda v: abs(v[0] - v[1]) / v[1]
ok("率の表：短い低下が何度も重なる世界でも、250 の世界と警報の数が同じくらい（重なった日は 1 回分・91 日で戻る）", far(same(6.0, 91)) < .08 and far(same(1.0, 91)) < .08 and far(same(3.0, 182)) < .08)
c5 = W5.case((365, .10, .5, "同じ", 30, {s: np.full(n, .02) for s, n in (("Hill", 21), ("Pen", 14), ("Kel", 6), ("Ama", 60))}, 3))
ok("率の表：率が高ければ、8 件・9 件以下にはならない・4 か所の方が警報が多い", c5["陸上 3 か所"]["全部"] == c5["4 か所"]["増えた分"] == 0 and c5["4 か所"]["警報の真ん中"] > c5["陸上 3 か所"]["警報の真ん中"] > 9)
row = lambda r, hit, out=1000, kind="同じ": {"本当の率": r, "率の形": kind, "回": 1000, "値が出た": out, "覆った": hit}
allr = lambda f, **k: [row(r, f(r), **k) for r in W.RATES]
ok("札：全部 95% 以上なら上限・境目でない", W.label(allr(lambda r: 960)) == {"札": "上限", "境目": False, "いちばん低い割合": .96, "率がここまでなら覆う": 1.0, "率ごと": {f"{r:g}": .96 for r in W.RATES}})
ok("札：93〜95% は上限で境目・93% ちょうども上限", W.label(allr(lambda r: 940))["境目"] and W.label(allr(lambda r: 930))["札"] == "上限" and W.label(allr(lambda r: 929))["札"] == "参考")
low = W.label(allr(lambda r: 960 if r < .5 else 900))
ok("札：率が高い時だけ覆わないなら参考で、覆う範囲を出す", (low["札"], low["率がここまでなら覆う"]) == ("参考", .25))
ok("札：低い率で覆わなければ、覆う範囲は値なし", W.label(allr(lambda r: 960 if r > .1 else 900))["率がここまでなら覆う"] is None)
ok("札：率の形のどちらかが覆わなくても参考", W.label(allr(lambda r: 960) + allr(lambda r: 900 if r == .1 else 960, kind="指数分布"))["札"] == "参考")
ok("札：値の出た回が 750 に満たなければ、付けられない", W.label(allr(lambda r: 740, out=749))["札"] == "札を付けられない" and W.label(allr(lambda r: 740, out=750))["札"] == "上限")

bad = [n for n, v in R if not v]
print(f"試験 {len(R) - len(bad)}/{len(R)}", *(["落ちた:"] + bad if bad else []), sep="\n" if bad else " ")
sys.exit(bool(bad))
