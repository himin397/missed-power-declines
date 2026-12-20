"""段階 74 の直し（222）の数え直し：222 の部品を使わずに、表から作り直して比べる。配列の読み込み・回帰の形・暦と上限の部品（221 の別の書き方のもの）は使う。
- 計算し直した組に漏れが無いか（元から鳴る風車は、関わる窓と、低下が終わった後の窓の全部・365 日を越える窓で初めて鳴った組は全部）・拾えたの定義・見張れた年数・上限・感度・隠した試験・見積もり 2 の 2 段の上限
- 記録の終わりまで続く低下の、学ぶ 12 か月の全部が後になる窓も入れる。どの窓を計算するかを決めずに全部の窓で確かめるのは `226`
- 当てはめ：直し_いつ.csv と 直し_後の窓.csv と 直し_続いた窓.csv から、でたらめに 48 個ずつ（発電所ごとに 12 個ずつ）と、隠した低下 24 個の「自分だけ外した時」をやり直す
使い方：.venv/bin/python -I 実験/223_段階74の直しの数え直し.py <結果/生 のフォルダ> <段階 74 の出力フォルダ>
"""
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


N = load("m221", "221_段階74の数え直し.py")
PLACE, PICK, LAND = N.PLACE, 12, ("Hill", "Pen", "Kel")
KEEP = {}


def refit(job):
    """(続く低下のずれ, 365 日で戻る低下のずれ)。学ぶ行にも、365 日ぶんだけ低下を入れる（関わる窓では、学ぶ期間の途中で低下が終わらないので、続く低下と同じ）"""
    raw, s, i, day, drop, x = job
    if isinstance(x, list):                                                 # 隠した低下の組：x＝同じ組の、ほかの風車の低下。自分は下げない
        return beyond(raw, s, i, day, x, drop)
    if s not in KEEP:
        KEEP.clear()
        KEEP[s] = N.Farm(s, raw)
    F, d = KEEP[s], dt.date.fromisoformat(day)
    if x.endswith("続"):                                                    # 学ぶ 12 か月の初めから、記録の終わりまで下げる
        return F.again(i, x[:-1], day, drop)
    a, z = F.at(d), F.at(d + dt.timedelta(days=365))
    (tl, yl), (te, ye) = F.pick(i, N.first(N.month(x, -12)), N.first(x)), F.pick(i, N.first(x), N.first(N.month(x, 6)))
    xl, xe = F.table(i, tl), F.table(i, te)
    keep = [c for c in range(xl.shape[1]) if (xl[:, c] == xl[:, c]).any()]                    # 値が 1 つも無い列を外す（NaN は自分と等しくない）
    ended = lambda t, y: np.array([w if u < z else v for u, v, w in zip(t.tolist(), y.tolist(), F.lower(t, y, a, drop).tolist())])
    f = float(N.A.M.fit(xl[:, keep], ended(tl, yl)).predict(xe[:, keep]).sum())
    return float(F.lower(te, ye, a, drop).sum()) / f - 1, math.fsum(ended(te, ye)) / f - 1


def beyond(raw, s, i, day, others, drop):
    """ほかの風車の低下だけを入れた記録で、始まりの日より後に終わる窓の全部のずれ"""
    if ("組", s) not in KEEP:
        KEEP.clear()
        KEEP["組", s] = N.Farm(s, raw)
    F = KEEP["組", s]
    was, q, t = F.p, np.array(F.p, dtype=float), np.arange(len(F.p))
    for j, d in others:
        q[:, j] = F.lower(t, q[:, j], F.at(dt.date.fromisoformat(d)), drop)
    F.p = q
    try:
        return {x: F.again(i, x, "2100-01-01", 0.0) for x in later(s, day)}
    finally:
        F.p = was


def later(s, day):
    """始まりの日より後に終わる窓"""
    return [x for x in (N.month(PLACE[s][3], 3 * k) for k in range(PLACE[s][4])) if N.first(N.month(x, 6)) > dt.date.fromisoformat(day)]


def many(jobs):
    from multiprocessing import get_context
    with get_context("spawn").Pool(6) as pool:
        return pool.map(refit, jobs, chunksize=1)


def episodes(site, marks):
    """窓の並びの中の、続いた印のかたまりの数"""
    bell = [N.month(PLACE[site][3], 3 * k) in marks for k in range(PLACE[site][4])]
    return sum(b and not (k and bell[k - 1]) for k, b in enumerate(bell))


def two(k, S, lam):
    """k 件以下になる確率：(同じ率, 風車ごとに指数分布でばらつく率)。後の方は、1 基ずつ幾何分布を足し込む"""
    m = lam * math.fsum(S)
    a = math.fsum(math.exp(-m + j * math.log(m) - math.lgamma(j + 1)) for j in range(k + 1)) if m > 0 else 1.0
    c = [1.0] + [0.0] * k
    for s in S:
        u = lam * s / (1 + lam * s)
        for j in range(k + 1):                                              # (1 − u) ÷ (1 − u z) を掛ける
            c[j] = (1 - u) * c[j] + (u * c[j - 1] if j else 0.0)
    return a, math.fsum(c)


def upto(m, n, p):
    """二項分布で m 以下になる確率"""
    return math.fsum(math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(m + 1))


def halve(f, lo, hi):
    """f(lo) が真・f(hi) が偽の境"""
    for _ in range(200):
        v = (lo + hi) / 2
        lo, hi = (v, hi) if f(v) else (lo, v)
    return (lo + hi) / 2


def stages(m, n, total):
    """2 段の上限。①見張れていない total − n 基から、「低下が無くて見張れていない」割合の上の端（2.5%）②その時に見張れる割合で、鳴った m 基以下になる確率が 2.5% より大きい、いちばん大きい q（0〜50% を 0.01% 刻みで全部見る）"""
    top = 1.0 if n == 0 else halve(lambda v: upto(total - n, total, v) > .025, 0.0, 1.0)
    keep = lambda q: upto(m, total, q * max(0.0, (1 - q - top) / (1 - q))) > .025
    alive = [j for j in range(5001) if keep(j / 10000)]
    return None if alive[-1] == 5000 else halve(keep, alive[-1] / 10000, (alive[-1] + 1) / 10000)


def turbines(k, S, lam):
    """鳴る風車が k 基以下になる確率（1 基は何回でも 1 件）：(同じ率, ばらつく率)"""
    out = []
    for p in ([1 - math.exp(-lam * s) for s in S], [1 - 1 / (1 + lam * s) for s in S]):
        c = {0: 1.0}
        for q in p:
            n = {}
            for j, v in c.items():
                n[j] = n.get(j, 0.0) + v * (1 - q)
                if j < k:
                    n[j + 1] = n.get(j + 1, 0.0) + v * q
            c = n
        out.append(math.fsum(c.values()))
    return out


def main():
    raw, top = sys.argv[1:]
    os.environ["OMP_NUM_THREADS"] = "1"
    rd = lambda f: N.rows(os.path.join(top, f))
    R, J, events = (json.load(open(os.path.join(top, f), encoding="utf-8")) for f in ("直し.json", "まとめ.json", "答え.json"))
    base, when, redo, tail, rest_, long, hide, off, ans = (rd(f) for f in ("元.csv", "いつ.csv", "直し_いつ.csv", "直し_後の窓.csv", "直し_後の窓_残り.csv", "直し_続いた窓.csv", "直し_隠した低下.csv", "直し_自分だけ外した.csv", "解答.csv"))
    bad, n = [], 0

    def same(name, x, y, tol=1e-9):
        nonlocal n
        b, m = N.kurabe.compare(x, y, tol, name)
        bad.extend(b)
        n += m
    lims = {s: N.thresholds(N.rows(os.path.join(raw, N.A.SITES[s]["table"])), s, N.A.SITES[s]["T"]) for s in PLACE}
    E = {}
    for r in base:
        E.setdefault((r["site"], int(r["i"])), {})[r["x"]] = float(r["e"])
    ring0 = {q: {x for x, e in v.items() if e < -lims[q[0]][q[1]]} for q, v in E.items()}
    days, years, again, gone = {}, {}, {}, {}
    for r in when:
        q = (r["site"], int(r["i"]), r["日"], float(r["低下"]))
        days.setdefault(q, {})[r["x"]] = float(r["e"])
        years[q] = float(r["年"])
    for r in redo:
        again.setdefault((r["site"], int(r["i"]), r["日"], float(r["低下"])), {})[r["x"]] = (float(r["続く"]), float(r["戻る"]))
    tail += rest_                                                           # 元から鳴らない風車で、関わる窓ではまだ拾えていない組の分
    for r in tail:
        gone.setdefault((r["site"], int(r["i"]), r["日"], float(r["低下"])), {})[r["x"]] = float(r["戻る"])
    out, checked, used = {}, 0, 0
    last = {(r["site"], int(r["i"]), float(r["低下"]), r["x"]): float(r["続く"]) for r in long}
    if len(last) != len(long) or set(last) != {(s, i, d, N.month(PLACE[s][3], 3 * k)) for s in PLACE for i in range(PLACE[s][0]) for d in N.SIZES for k in range(4, PLACE[s][4])}:
        bad.append(("直し_続いた窓.csv の組が違う", len(last), len(long)))
    for q, v in days.items():
        s, i, day, drop = q
        t, near = -lims[s][i], [x for x, _ in N.touched(s, day)]
        over = lambda x: N.first(N.month(x, 6)) > dt.date.fromisoformat(day) + dt.timedelta(days=365)
        mine, more = again.get(q, {}), gone.get(q, {})
        d0 = dt.date.fromisoformat(day)
        aft, need = [x for x in (N.month(PLACE[s][3], 3 * k) for k in range(PLACE[s][4])) if 0 <= (N.first(N.month(x, -12)) - d0).days < 365], []
        for k, name in enumerate(("続く", "戻る")):
            if ring0[s, i]:
                if list(mine) != near:
                    bad.append((q, "計算し直した窓が足りない", len(mine)))
                    continue
                marks = {x for x in near if mine[x][k] < t} | {x for x in ring0[s, i] if x not in near}
                if name == "続く":
                    marks = {x for x in marks if x in near or x not in later(s, day)} | {x for x in later(s, day) if x not in near and last[s, i, drop, x] < t}
                if name == "戻る":
                    marks = {x for x in marks if x not in more} | {x for x, e in more.items() if e < t}
                out[q, name] = episodes(s, marks) > episodes(s, ring0[s, i])
            else:
                hit = [x for x in near if x in v and v[x] < t]
                if hit and over(hit[0]):
                    if not mine or list(mine) != near[near.index(hit[0]):]:
                        bad.append((q, "365 日を越える窓で初めて鳴った組が、計算し直されていない", hit[0]))
                        continue
                    out[q, name] = any(e[k] < t for e in mine.values())
                else:
                    out[q, name] = bool(hit) or name == "続く" and any(last[s, i, drop, x] < t for x in later(s, day) if x not in near)
                    if mine:
                        bad.append((q, "要らない組が計算し直されている", ""))
                if name == "戻る" and not out[q, name]:                         # 関わる窓でまだ拾えていなければ、終わった後の窓を見る
                    need = aft
                    out[q, name] = any(e < t for e in more.values())
        want = aft if ring0[s, i] else need
        used += len(want)
        if list(more) != want:
            bad.append((q, "低下が終わった後の窓が違う", len(more)))
        for x, (a, b) in mine.items():
            checked += 1
            if x in v:
                same(f"{q} {x} 前の値", a, v[x])
            if not over(x):
                same(f"{q} {x} 365 日の中", a, b)
            elif b < a:                                                     # 365 日より後に使う行が無ければ、等しくなる
                bad.append((q, x, "戻る低下の方が下がっている"))
    print("組のまとめまで：比べた値", n, "・計算し直した窓", checked, "・違い", len(bad), flush=True)
    random.seed(223)
    some = [r for s in PLACE for r in random.sample([r for r in redo if r["site"] == s], min(PICK, sum(r["site"] == s for r in redo)))]
    if used != len(tail):
        bad.append(("低下が終わった後の窓の数", used, len(tail)))
    same("低下が終わった後の窓", R["低下が終わった後の窓［計算した数・ずれが元より上がった数・元からの警報が消えた数］"], [used, sum(float(r["戻る"]) > E[r["site"], int(r["i"])][r["x"]] for r in tail), sum(r["x"] in ring0[r["site"], int(r["i"])] and not float(r["戻る"]) < -lims[r["site"]][int(r["i"])] for r in tail)])
    far = {(r["site"], int(r["i"]), float(r["低下"]), r["x"]): (E[r["site"], int(r["i"])][r["x"]], float(r["続く"]), -lims[r["site"]][int(r["i"])]) for r in long}.values()
    same("続いた窓", R["学ぶ 12 か月の全部が低下の後になる窓［計算した数・元とのずれの違いの、いちばん大きい絶対値・新しく鳴った数・元からの警報が消えた数］"], [len(last), max(abs(b - a) for a, b, _ in far), sum(b < t <= a for a, b, t in far), sum(a < t <= b for a, b, t in far)])
    tip = [r for s in PLACE for r in random.sample([r for r in long if r["site"] == s], PICK)]
    for r, e in zip(tip, many([(raw, r["site"], int(r["i"]), str(N.first(N.month(r["x"], -12))), float(r["低下"]), r["x"] + "続") for r in tip])):
        same(f"続いた窓の当てはめ {r['site']} {r['i']} {r['x']} {r['低下']}", float(r["続く"]), e)
    past = [r for s in PLACE for r in random.sample([r for r in tail if r["site"] == s], min(PICK, sum(r["site"] == s for r in tail)))]
    for r, e in zip(past, many([(raw, r["site"], int(r["i"]), r["日"], float(r["低下"]), r["x"]) for r in past])):
        same(f"終わった後の当てはめ {r['site']} {r['i']} {r['日']} {r['x']} {r['低下']}", float(r["戻る"]), e[1])
    for r, e in zip(some, many([(raw, r["site"], int(r["i"]), r["日"], float(r["低下"]), r["x"]) for r in some])):
        same(f"当てはめ {r['site']} {r['i']} {r['日']} {r['x']} {r['低下']}", [float(r["続く"]), float(r["戻る"])], list(e))

    Y = {(s, d, name): [math.fsum(years[q] for q in days if q[:2] == (s, i) and q[3] == d and out.get((q, name))) for i in range(PLACE[s][0])] for s in PLACE for d in N.SIZES for name in ("続く", "戻る")}
    span, k = J["見積もり 1：急な低下"]["見張った年数（風車 × 年）"], {s: sum(episodes(s, ring0[s, i]) for i in range(PLACE[s][0])) for s in PLACE}

    # ---- 隠した試験
    solved = {}
    for r in ans:
        solved.setdefault((int(r["組"]), r["site"], int(r["i"])), {})[r["x"]] = float(r["e"])
    alone = {}
    for r in hide:
        alone.setdefault(int(r["番"]), {})[r["x"]] = float(r["1 基だけ"])
        v = events[int(r["番"])]
        same(f"道 {r['番']} {r['x']}", float(r["道"]), solved[v["組"], v["site"], v["i"]][r["x"]])
    quiet = {}
    for r in off:
        quiet.setdefault(int(r["番"]), {})[r["x"]] = float(r["e"])
    few = random.sample(range(len(events)), min(24, len(events)))
    few.sort(key=lambda c: events[c]["site"])
    for c, r in zip(few, many([(raw, events[c]["site"], events[c]["i"], events[c]["日"], .03, [(v["i"], v["日"]) for j, v in enumerate(events) if (v["組"], v["site"]) == (events[c]["組"], events[c]["site"]) and j != c]) for c in few])):
        same(f"自分だけ外した {c}", quiet[c], r)
    pairs = []
    for c, v in enumerate(events):
        q, t = (v["site"], v["i"]), -lims[v["site"]][v["i"]]
        near, all_ = [x for x, _ in N.touched(v["site"], v["日"])], later(v["site"], v["日"])
        if sorted(alone[c]) != sorted(near) or sorted(quiet[c]) != sorted(all_):
            bad.append((c, "関わる窓が足りない", ""))
        marks = lambda w: episodes(v["site"], {x for x, e in w.items() if e < t})
        now, zero = solved[(v["組"], *q)], episodes(v["site"], ring0[q])
        left = marks({x: quiet[c].get(x, e) for x, e in now.items()})
        pairs.append((marks(now) > left, marks({**E[q], **alone[c], **{x: last[(*q, .03, x)] for x in all_ if x not in near}}) > zero, left > zero))
    got, solo = sum(v[0] for v in pairs), sum(v[1] for v in pairs)
    three = [sum(v[:2] == w for v in pairs) for w in ((True, True), (False, True), (True, False))]
    want = math.fsum(math.fsum(Y[v["site"], .03, "続く"]) / span[v["site"]] for v in events)
    diff = (got - want) / len(events)
    count = lambda w, s: sum(p[w] for p, v in zip(pairs, events) if v["site"] == s)
    same("隠した試験", R["隠した試験（直した定義）"], {"低下の数": len(events), "拾えた数": got, "予想の数": want, "差": diff, "答え": "はい" if -.1 <= diff <= .1 else "いいえ", "境目": .07 <= abs(diff) <= .13, "1 基だけなら拾えた数": solo, "比": got / solo, "両方で拾えた・一緒だと失った・一緒だと増えた": three, "その風車の低下を外しても、元の記録より警報が増えた数": sum(v[2] for v in pairs),
                                                          "発電所ごと［拾えた・1 基だけ・低下］": {s: [count(0, s), count(1, s), sum(v["site"] == s for v in events)] for s in PLACE}})
    # ---- 上限
    places = {"4 か所": list(PLACE), "陸上 3 か所": [s for s in LAND if s in PLACE], **{s: [s] for s in PLACE}}
    loose = min(1.0, got / solo)
    rung = {s: sum(bool(ring0[s, i]) for i in range(PLACE[s][0])) for s in PLACE}
    same("警報の鳴った風車", R["警報の鳴った風車"], rung)
    for d in N.SIZES:
        for name, title in (("続く", "記録の終わりまで続く低下"), ("戻る", "365 日で戻る低下")):
            same(f"{d} {title}", R["急な低下"][f"{d * 100:g}%"][title], {"拾える割合": {s: math.fsum(Y[s, d, name]) / span[s] for s in PLACE}, "1 日も拾えない風車": {s: Y[s, d, name].count(0) for s in PLACE}, "上限": {p: N.limit(sum(k[s] for s in w), [y for s in w for y in Y[s, d, name]], loose) for p, w in places.items()}})
        for p in ("4 か所", "陸上 3 か所"):
            w, kk = places[p], sum(k[s] for s in places[p])
            T = R["急な低下"][f"{d * 100:g}%"]["365 日で戻る低下・感度"][p]
            # 見逃した低下の後を除く近似式：2 つの端で 5%・初めの端より下は全部 5% より大きく・間は全部 5% より小さい
            part = {s: loose * math.fsum(Y[s, d, "戻る"]) / span[s] for s in w}
            high = lambda lam: max(two(kk, [y * loose * max(0, 1 - lam * (1 - part[s])) for s in w for y in Y[s, d, "戻る"]], lam))
            a, z = T["見逃した低下の後の 12 か月を除く近似式［初めて 5% を下回る・また上回る］"]
            same(f"{d} {p} 見逃した低下の後（端）", [.05, .05], [high(a), high(z)], 1e-8)
            same(f"{d} {p} 見逃した低下の後（間と外）", [True, True, True], [all(high(a * j / 100) > .05 for j in range(1, 100)), all(high(a + (z - a) * j / 200) < .05 for j in range(1, 200)), high(z * 1.01) > .05])
            same(f"{d} {p} 1 基は何回でも 1 件", .05, max(turbines(sum(rung[s] for s in w), [y * loose for s in w for y in Y[s, d, "戻る"]], T["1 基の低下は何回でも 1 件"])), 1e-8)
            # 揺れも入れた値は、別の乱数で出し直す（引き直し 3,000 回の揺れのぶんの違いを許す）
            g, hit = random.Random(99), [0.0, 0.0]
            for _ in range(3000):
                both, lost, more = (g.gammavariate(c + .5, 1) for c in three)
                r = min(1.0, (both + more) / (both + lost))
                hit = [a + b for a, b in zip(hit, two(kk, [r * g.choice(Y[s, d, "戻る"]) for s in w for _ in Y[s, d, "戻る"]], T["拾える割合と比の揺れも入れる"]))]
            same(f"{d} {p} 揺れも入れた", .05, max(hit) / 3000, 4e-3)
    up = [[math.fsum(Y[s, d, "戻る"]) / span[s] for s in PLACE] for d in sorted(N.SIZES)]
    same("大きいほど下がらない", R["低下が大きいほど、どこでも拾える割合が下がらない（365 日で戻る低下）"], all(a <= b <= c for a, b, c in zip(*up)))
    same("主", R["主（直した後・3%・365 日で戻る低下）"], {p: N.limit(sum(k[s] for s in places[p]), [y for s in places[p] for y in Y[s, .03, "戻る"]], loose)["上限（1 基 1 年あたり）"] for p in ("4 か所", "陸上 3 か所")})
    # ---- 見積もり 2
    for name, v in J["見積もり 2：ゆっくりした低下"].items():
        for r, w in v["低下の速さごと"].items():
            add = lambda d, keep: sum(d[s] for s in keep)
            mine = {f"{p}［直した・前］": [stages(add(v["鳴った風車"], places[p]), add(w["見張れている風車"], places[p]), add(v["風車"], places[p])), N.part(add(v["鳴った風車"], places[p]), add(w["見張れている風車"], places[p]))] for p in ("4 か所", "陸上 3 か所")}
            same(f"見積もり 2 {name} {r}", R["ゆっくりした低下（参考値）"][name][r], mine, 1e-7)
    for b in bad[:20]:
        print("違う", b)
    print(f"数え直し：{n - len(bad)}/{n} が同じ（当てはめ {len(some)} 個・低下が終わった後の窓の当てはめ {len(past)} 個・続いた窓の当てはめ {len(tip)} 個・自分だけ外した低下 {len(few)} 個を含む）")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
