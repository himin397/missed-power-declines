"""段階 74 の数え直し：218・219・220 の部品を使わずに、別の書き方で作り直して比べる（回帰の形と、配列の読み込みだけは共通）。
- 見張れた年数・警報のまとめ・上限 2 通り（ポアソンは和の式・ばらつく率は多項式の漸化式。どちらも二分法）・見積もり 2（閾値と定格より下の割合も配列から）・判定
- 窓の途中で始まる低下のずれは、配列から全部。学び直しは、でたらめに選んだ 60 個（発電所ごとに 15 個）をやり直す
- いつ.csv の組：くじの日ごとに、関わる窓が頭から順に並び、拾えた所で終わっていること
- 目隠し：1 基だけに入れた時は、くじの低下の全部で、途中の窓は配列から・学び直しは関わる窓の全部をやり直す。道の照合（解答と同じずれになるか）は、でたらめに選んだ 10 個の低下で、配列に自分で低下を入れてやり直す
使い方：.venv/bin/python -I 実験/221_段階74の数え直し.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <答えの JSON> <解答の CSV>
"""
import calendar
import csv
import datetime as dt
import importlib.util
import json
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A, kurabe = load("m218", "218_急な低下はいつ始まっても拾えるか.py"), load("kurabe", "kurabe.py")           # A からは、配列の読み込み（arrays）だけを使う
# 名前: 風車・定格・配列の初日・見張る期間の初めの月・窓の数・くじの間隔・閾値を作る期間
PLACE = {"Hill": (21, 2300, "2016-01-01", "2019-01", 9, 1, "2017-01", "2019-01"), "Pen": (14, 2050, "2018-01-01", "2021-07", 9, 1, "2019-07", "2021-07"),
         "Kel": (6, 2050, "2018-01-01", "2021-01", 15, 1, "2019-01", "2021-01"), "Ama": (60, 2000, "2009-01-01", "2012-01", 14, 3, "2010-01", "2012-01")}
SIZES, PICK = (.02, .03, .05), 15


def month(x, k=0):
    y, m = int(x[:4]), int(x[5:7]) - 1 + k
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def first(x):
    return dt.date(int(x[:4]), int(x[5:7]), 1)


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def quantile(v, q):
    v = sorted(v)
    k = (len(v) - 1) * q
    a = math.floor(k)
    return v[a] + (v[min(a + 1, len(v) - 1)] - v[a]) * (k - a)


def size(v, n):
    """風車ごとの 0 からのずれの大きさ（全体の値に 10 個ぶん寄せる）。v＝[(風車, ずれ)]"""
    pool = sum(e * e for _, e in v) / len(v)
    return {i: math.sqrt((sum(e * e for j, e in v if j == i) + 10 * pool) / (sum(j == i for j, _ in v) + 10)) for i in range(n)}


def thresholds(table, site, names):
    n, a, z = PLACE[site][0], PLACE[site][6], PLACE[site][7]
    v = [(names.index(r["turbine"]), r["x"], float(r["e"])) for r in table if r.get("kind", "e6") == "e6" and float(r.get("k") or 0) == 0 and r["e"] and month(r["x"], 6) <= z]
    half = month(a, 12)
    early, late = [(i, e) for i, x, e in v if month(x, 6) <= half], [(i, e) for i, x, e in v if x >= half]
    s, t, every = size(early, n), size(late, n), size([(i, e) for i, _, e in v], n)
    q = quantile([e / s[i] for i, e in late] + [e / t[i] for i, e in early], .01)
    return [-q * every[i] for i in range(n)]


def bisect(f, lo, hi):
    while f(hi) > 0:
        hi *= 2
        if hi > 1e9:
            return None
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def poisson(k, total):
    return bisect(lambda v: sum(math.exp(-v * total + j * math.log(v * total) - math.lgamma(j + 1)) for j in range(k + 1)) - .05, 1e-12, 1.0) if total > 0 else None


def uneven(k, S):
    """1 ÷ Π(1 + λS(1 − z)) の z の係数を、対数の微分の漸化式で出す"""
    S = [s for s in S if s > 0]

    def below(v):
        u = [v * s / (1 + v * s) for s in S]
        c = [math.exp(sum(math.log(1 - x) for x in u))]
        for n in range(1, k + 1):
            c.append(sum(sum(x ** j for x in u) * c[n - j] for j in range(1, n + 1)) / n)
        return sum(c) - .05
    return bisect(below, 1e-12, 1.0) if S else None


def limit(k, S, loose=1.0):
    S = [s * loose for s in S]
    a, b = poisson(k, math.fsum(S)), uneven(k, S)
    return {"警報": k, "見張れた年数": math.fsum(S), "点の値（警報 ÷ 見張れた年数）": k / math.fsum(S), "①同じ率": a, "②ばらつく率": b, "上限（1 基 1 年あたり）": None if a is None or b is None else max(a, b)}


def part(m, N):
    """二項分布の和が 5% になる割合"""
    if not N:
        return None
    if m >= N:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        p = (lo + hi) / 2
        lo, hi = (p, hi) if sum(math.comb(N, j) * p ** j * (1 - p) ** (N - j) for j in range(m + 1)) > .05 else (lo, p)
    return (lo + hi) / 2


def touched(site, day):
    """くじの日に関わる窓 [(頭, 途中 か 前)]"""
    d, out = dt.date.fromisoformat(day), []
    for k in range(PLACE[site][4]):
        x = month(PLACE[site][3], 3 * k)
        if first(x) <= d < first(month(x, 6)):
            out.append((x, "途中"))
        elif first(month(x, -12)) < d < first(x):
            out.append((x, "前"))
    return out


class Farm:
    def __init__(self, site, raw):
        self.p, self.ok, self.d = A.arrays(site, raw)
        self.site, self.n, self.rated = site, PLACE[site][0], PLACE[site][1]
        self.zero, self.live = dt.date.fromisoformat(PLACE[site][2]), self.ok.sum(1)

    def at(self, d):
        return (d - self.zero).days * 144

    def pick(self, i, a, z):
        t = np.arange(self.at(a), min(self.at(z), len(self.p)))
        mates = self.live[t] - self.ok[t, i]
        t = t[self.ok[t, i] & (mates >= max(1, self.n // 2)) & ~np.isnan(self.d[t])]
        return t, self.p[t, i].astype(np.float64)

    def table(self, i, t):
        x = np.array(self.p[t], dtype=self.p.dtype)
        x[~self.ok[t]] = np.nan
        x = np.delete(x, i, axis=1)
        r = np.deg2rad(self.d[t])
        return np.column_stack([x, np.sin(r), np.cos(r), np.nanmedian(x, axis=1)])

    def lower(self, t, y, at, drop):
        y = y.copy()
        y[(t >= at) & (y < .97 * self.rated)] *= 1 - drop
        return y

    def again(self, i, x, day, drop):
        """学ぶ行にも低下を入れて、学び直したずれ"""
        a = self.at(dt.date.fromisoformat(day))
        (tl, yl), (te, ye) = self.pick(i, first(month(x, -12)), first(x)), self.pick(i, first(x), first(month(x, 6)))
        xl, xe = self.table(i, tl), self.table(i, te)
        keep = ~np.isnan(xl).all(axis=0)
        f = A.M.fit(xl[:, keep], self.lower(tl, yl, a, drop) if first(x) > dt.date.fromisoformat(day) else yl).predict(xe[:, keep]).sum()
        return float(self.lower(te, ye, a, drop).sum() / f - 1)


def refit(job):
    """並列の子：低下 1 つ（か、学び直し 1 つ）のずれ。配列は、子が初めて使う時に読む"""
    if isinstance(job, int):                                            # 並列の確かめだけ（計算はしない）
        return job * job
    raw, what, site, i, day, others, x, drop = job
    if (site,) not in KEEP:
        KEEP.clear()
        KEEP[site,] = Farm(site, raw)
    F = KEEP[site,]
    if what == "学び直し":
        return F.again(i, x, day, drop)
    if what == "1 基だけ":
        return {w: F.again(i, w, day, drop) for w, _ in touched(site, day)}
    back = F.p
    q = np.array(F.p, dtype=float)
    t = np.arange(len(q))
    for j, d in others:
        q[:, j] = F.lower(t, q[:, j], F.at(dt.date.fromisoformat(d)), drop)
    F.p = q
    try:
        return {w: F.again(i, w, "2100-01-01", 0.0) for w, _ in touched(site, day)}
    finally:
        F.p = back


KEEP = {}


def many(jobs):
    from multiprocessing import get_context
    with get_context("spawn").Pool(6) as pool:
        return pool.map(refit, jobs, chunksize=1)


def main():
    if sys.argv[1:] == ["並列"]:
        print("並列", many([1, 2, 3]))
        return
    raw, folder, key, ans = sys.argv[1:]
    os.environ["OMP_NUM_THREADS"] = "1"
    J = json.load(open(os.path.join(folder, "まとめ.json"), encoding="utf-8"))
    base, when, pairs = (rows(os.path.join(folder, f + ".csv")) for f in ("元", "いつ", "年どうし"))
    bad, n = [], 0

    def same(name, x, y, tol=1e-9):
        nonlocal n
        b, m = kurabe.compare(x, y, tol, name)
        bad.extend(b)
        n += m
    E = {(r["site"], int(r["i"]), r["x"]): (float(r["e"]), float(r["見込み"])) for r in base}
    if len(E) != len(base) or set(E) != {(s, i, month(v[3], 3 * k)) for s, v in PLACE.items() for i in range(v[0]) for k in range(v[4])}:
        sys.exit("止める：元.csv の組が違う")
    lims, farms = {}, {}
    for s in PLACE:
        lims[s], farms[s] = thresholds(rows(os.path.join(raw, A.SITES[s]["table"])), s, A.SITES[s]["T"]), Farm(s, raw)

    # ---- いつ.csv：組の並び・くじの日・途中の窓のずれ・鳴ったか
    runs = {}
    for r in when:
        runs.setdefault((r["site"], int(r["i"]), r["日"], float(r["低下"])), []).append(r)
    random.seed(74)
    again = {s: random.sample([r for r in when if r["site"] == s and r["窓"] == "前"], PICK) for s in PLACE}
    total, found = {}, {}
    for (s, i, day, drop), v in runs.items():
        W, lim, F = touched(s, day), lims[s][i], farms[s]
        same(f"{s} {i} {day} {drop} 窓の並び", [[r["x"], r["窓"]] for r in v], [list(w) for w in W[:len(v)]])
        hit = False
        for k, r in enumerate(v):
            e0, f0 = E[s, i, r["x"]]
            e = float(r["e"])
            if r["窓"] == "途中":
                t, y = F.pick(i, first(r["x"]), first(month(r["x"], 6)))
                mine = float(F.lower(t, y, F.at(dt.date.fromisoformat(day)), drop).sum() / f0 - 1)
                same(f"{s} {i} {day} {drop} {r['x']} ずれ", e, mine)
            new = e < -lim and not e0 < -lim
            same(f"{s} {i} {day} {drop} {r['x']} 新しく", r["新しく"] == "True", new)
            same(f"{s} {i} {day} {drop} {r['x']} 閾値", float(r["閾値"]), lim)
            hit = hit or new
            if new and k != len(v) - 1:
                bad.append((f"{s} {i} {day} {drop}", "拾えた後も続いている", ""))
        if not hit and len(v) != len(W):
            bad.append((f"{s} {i} {day} {drop}", "拾えていないのに、窓が残っている", ""))
        total.setdefault((s, drop), {}).setdefault((i, day), hit)
    for s, v in PLACE.items():
        end = 3 * (v[4] - 1) + 6
        strata = [(month(v[3], k), month(v[3], min(k + v[5], end))) for k in range(0, end, v[5])]
        for drop in SIZES:
            got = total[s, drop]
            if len(got) != v[0] * len(strata):
                bad.append((s, "くじの日の数", len(got)))
            years = [0.0] * v[0]
            for i in range(v[0]):
                for a, z in strata:
                    inside = [h for (j, d), h in got.items() if j == i and first(a) <= dt.date.fromisoformat(d) < first(z)]
                    if len(inside) != 1:
                        bad.append((f"{s} {i} {a}", "くじの日が 1 つでない", len(inside)))
                    elif inside[0]:
                        years[i] += (first(z) - first(a)).days / 365.25
            found[s, drop] = years
    some = [r for s in PLACE for r in again[s]]
    for r, e in zip(some, many([(raw, "学び直し", r["site"], int(r["i"]), r["日"], None, r["x"], float(r["低下"])) for r in some])):
        same(f"学び直し {r['site']} {r['i']} {r['日']} {r['x']} {r['低下']}", float(r["e"]), e)
    print("いつ.csv まで：比べた値", n, "・違い", len(bad), flush=True)

    # ---- 判定（答えを隠した低下）
    events, S, K = json.load(open(key, encoding="utf-8")), rows(ans), json.load(open(os.path.join(folder, "目隠し.json"), encoding="utf-8"))
    now = {(int(r["組"]), r["site"], int(r["i"]), r["x"]): float(r["e"]) for r in S}
    if len(now) != len(S) or len(S) != 4 * len(E):
        sys.exit("止める：解答の組が違う")
    ring = lambda q: now[q] < -lims[q[1]][q[2]] and not E[q[1:]][0] < -lims[q[1]][q[2]]
    span = {s: sum((first(month(v[3], k + 1)) - first(month(v[3], k))).days for k in range(3 * (v[4] - 1) + 6)) / 365.25 * v[0] for s, v in PLACE.items()}
    p = {s: math.fsum(found[s, .03]) / span[s] for s in PLACE}
    got = [any(ring((e["組"], e["site"], e["i"], x)) for x, _ in touched(e["site"], e["日"])) for e in events]
    want = math.fsum(p[e["site"]] for e in events)
    diff = (sum(got) - want) / len(events)
    struck = {(e["組"], e["site"], e["i"]) for e in events}
    order = sorted(range(len(events)), key=lambda n: events[n]["site"])
    solo = dict(zip(order, many([(raw, "1 基だけ", events[n]["site"], events[n]["i"], events[n]["日"], None, None, .03) for n in order])))
    one = [any(e < -lims[v["site"]][v["i"]] and not E[v["site"], v["i"], x][0] < -lims[v["site"]][v["i"]] for x, e in solo[n].items()) for n, v in enumerate(events)]
    few = random.sample(order, min(10, len(order)))
    for c, r in zip(few, many([(raw, "一緒に", events[n]["site"], events[n]["i"], events[n]["日"], [(v["i"], v["日"]) for v in events if (v["組"], v["site"]) == (events[n]["組"], events[n]["site"])], None, .03) for n in few])):
        for x, e in r.items():
            same(f"道の照合 {c} {x}", now[events[c]["組"], events[c]["site"], events[c]["i"], x], e)
    if not K["道の照合（比べた窓・いちばん大きい違い）"][1] <= 1e-9:
        bad.append(("目隠し", "道の照合", K["道の照合（比べた窓・いちばん大きい違い）"]))
    same("目隠しの一覧", [[v["組"], v["site"], v["i"], v["日"], v["拾えた"], v["1 基だけなら拾えた"], v["予想"]] for v in K["一覧"]], [[v["組"], v["site"], v["i"], v["日"], g, o, p[v["site"]]] for v, g, o in zip(events, got, one)])
    same("目隠し", {k: v if k != "道の照合（比べた窓・いちばん大きい違い）" else v[:1] for k, v in K.items() if k != "一覧"}, {
        "低下の数": len(events), "拾えた数": sum(got), "予想の数": want, "拾えた割合": sum(got) / len(events), "予想の割合": want / len(events), "差": diff,
        "答え": "いいえ" if diff > .1 or diff < -.1 else "はい", "境目": .07 <= abs(diff) <= .13, "道の照合（比べた窓・いちばん大きい違い）": [sum(len(touched(e["site"], e["日"])) for e in events)],
        "1 基だけなら拾えた数": sum(one), "比（拾えた ÷ 1 基だけなら拾えた）": sum(got) / sum(one), "1 基だけなら拾えて、一緒だと拾えない": sum(o > g for o, g in zip(one, got)), "一緒だと拾えて、1 基だけなら拾えない": sum(o < g for o, g in zip(one, got)),
        "発電所ごと［拾えた・1 基だけなら拾えた・低下・予想の割合］": {s: [sum(g for g, e in zip(got, events) if e["site"] == s), sum(o for o, e in zip(one, events) if e["site"] == s), sum(e["site"] == s for e in events), p[s]] for s in PLACE},
        "低下を入れていない風車で、新しく鳴った窓": sum(ring(q) for q in now if q[:3] not in struck), "低下を入れていない風車の窓": sum(q[:3] not in struck for q in now),
        "元は鳴っていて、鳴らなくなった窓": sum(E[q[1:]][0] < -lims[q[1]][q[2]] <= now[q] for q in now)})
    loose = min(1.0, sum(got) / sum(one))

    # ---- 見積もり 1
    k = {}
    for s, v in PLACE.items():
        k[s] = 0
        for i in range(v[0]):
            bell = [E[s, i, month(v[3], 3 * q)][0] < -lims[s][i] for q in range(v[4])]
            k[s] += sum(b and not (q and bell[q - 1]) for q, b in enumerate(bell))
    rang = sum(E[q][0] < -lims[q[0]][q[1]] for q in E)
    mine = {"警報の数（まとめた後）": k, "見張った年数（風車 × 年）": span, "警報 ÷ 見張った年数": sum(k.values()) / math.fsum(span.values()), "同・段階 17 の数え方（鳴った窓の割合 × 年 4 回）": 4 * rang / len(E), "低下の大きさごと": {}}
    for drop in SIZES:
        pool = lambda keep, v=1.0: limit(sum(k[s] for s in keep), [y for s in keep for y in found[s, drop]], v)
        mine["低下の大きさごと"][f"{drop * 100:g}%"] = {"拾える割合": {s: math.fsum(found[s, drop]) / span[s] for s in PLACE}, "4 か所": pool(list(PLACE), loose), "4 か所（1 基だけが下がるとした時）": pool(list(PLACE)),
                                                       "発電所ごと": {s: pool([s], loose) for s in PLACE}, "1 か所ずつ抜いた": {s: pool([t for t in PLACE if t != s], loose) if len(PLACE) > 1 else J["見積もり 1：急な低下"]["低下の大きさごと"][f"{drop * 100:g}%"]["1 か所ずつ抜いた"][s] for s in PLACE}}
    r = [mine["低下の大きさごと"][f"{d * 100:g}%"]["拾える割合"] for d in SIZES]
    mine["低下が大きいほど、どこでも拾える割合が下がらない"] = all(r[0][s] <= r[1][s] <= r[2][s] for s in PLACE)
    same("見積もり 1", J["見積もり 1：急な低下"], mine)
    best = mine["低下の大きさごと"]["3%"]["4 か所"]["上限（1 基 1 年あたり）"]
    same("主", J["見積もり 1 の主（1 基 1 年あたりの上限）"], best)
    same("判定", J["判定：答えを隠した低下を、予想どおりに拾えるか"], {"答え": "いいえ" if diff > .1 or diff < -.1 else "はい", "境目": .07 <= abs(diff) <= .13, "差": diff, "拾えた数": sum(got), "低下の数": len(events), "予想の数": want, "1 基だけなら拾えた数": sum(one), "比（拾えた ÷ 1 基だけなら拾えた）": sum(got) / sum(one)})

    # ---- 見積もり 2（閾値と s を作り直す）
    start = {"Hill": "2016-01", "Pen": "2018-07", "Kel": "2018-01", "Ama": "2009-01"}
    source = {"Hill": "段階18/Hill.csv", "Pen": "段階18/Pen.csv", "Kel": "段階18/Kel.csv", "Ama": "段階27/ゆっくり.csv"}
    num = lambda x: int(x[:4]) * 12 + int(x[5:7]) - 1
    Q = {}
    for s in PLACE:
        names, F = A.SITES[s]["T"], farms[s]
        old = [(num(r["b"]), int(r["g"]), names.index(r["turbine"]), float(r["e"]), int(r.get("n") or r["n_e"])) for r in rows(os.path.join(raw, source[s])) if r["e"] and float(r.get("r") or 0) == 0]
        for b, g, i, e, cnt in old:
            a = b + 12 * g
            if g not in (2, 3) or a < num(start[s]) + 36:
                continue
            past = [w / math.sqrt(h) for c, h, j, w, _ in old if j != i and c + 12 * h + 12 <= a]
            if not past:
                continue
            q5 = quantile(past, .05)
            if not q5 < 0:
                continue
            x = f"{a // 12:04d}-{a % 12 + 1:02d}"
            t, y = F.pick(i, first(x), first(month(x, 12)))
            if len(t) != cnt:
                bad.append((f"年どうし {s} {i} {x} {g}", cnt, len(t)))
            Q[s, i, g, a] = (e, q5 * math.sqrt(g), float(y[y < .97 * F.rated].sum() / y.sum()))
    theirs = {(r["site"], int(r["i"]), int(r["g"]), int(r["a"]) + 1970 * 12): (float(r["e"]), float(r["閾値"]), float(r["s"])) for r in pairs if int(r["g"]) in (2, 3)}
    same("年どうしの表", {str(q): list(v) for q, v in theirs.items()}, {str(q): list(v) for q, v in Q.items()})

    def slow(g, pick):
        use = {}
        for (s, i, h, a), v in Q.items():
            if h == g and ((s, i) not in use or pick(a, use[s, i][0]) == a):
                use[s, i] = (a, v)
        ring_ = {s: sorted(i for (t, i), (_, v) in use.items() if t == s and v[0] < v[1]) for s in PLACE}
        out = {"風車": {s: sum(t == s for t, _ in use) for s in PLACE}, "鳴った風車": {s: len(v) for s, v in ring_.items()}, "鳴った風車の名前": sorted(f"{s} {A.SITES[s]['T'][i]}" for s, v in ring_.items() for i in v), "低下の速さごと": {}}
        for rate in (.005, .01, .016):
            N = {s: sum((1 + v[0]) * (1 - rate * g * v[2]) - 1 < v[1] for (t, _), (_, v) in use.items() if t == s) for s in PLACE}
            m = out["鳴った風車"]
            out["低下の速さごと"][f"年 {rate * 100:g}%"] = {"見張れている風車": N, "4 か所": {"鳴った": sum(m.values()), "見張れている": sum(N.values()), "上限（割合）": part(sum(m.values()), sum(N.values()))}, "1 か所ずつ抜いた上限（割合）": {s: part(sum(m.values()) - m[s], sum(N.values()) - N[s]) for s in PLACE}, "発電所ごとの上限（割合）": {s: part(m[s], N[s]) for s in PLACE}}
        return out
    T = J["見積もり 2：ゆっくりした低下"]
    for v in T.values():
        v["鳴った風車の名前"] = sorted(v["鳴った風車の名前"])
    mine = {"3 年離れ・いちばん新しい組": slow(3, max), "3 年離れ・いちばん古い組": slow(3, min), "2 年離れ・いちばん新しい組": slow(2, max)}
    same("見積もり 2", T, mine)
    same("見積もり 2 の主", J["見積もり 2 の主（風車の割合の上限・新しい組と古い組の大きい方）"], max(v["低下の速さごと"]["年 1%"]["4 か所"]["上限（割合）"] for k, v in mine.items() if k[0] == "3"))
    for b in bad[:20]:
        print("違う", b)
    print(f"数え直し：{n - len(bad)}/{n} が同じ（学び直し {len(some)} 個・1 基だけの低下 {len(events)} 個・道の照合 {len(few)} 個を含む）")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
