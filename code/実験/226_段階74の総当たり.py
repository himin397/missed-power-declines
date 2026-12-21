"""段階 74 の「拾えた」の答え（222 の found・hidden）を、どの窓を計算し直すかを決めずに確かめる：低下を記録そのものに入れて、判定する窓の全部で見込みを学び直し、まとめた警報の数を比べる。
222 と 223 は「この窓だけ計算し直せば足りる」という同じ考え方を使うので、窓の選び方が間違っていても両方が同じ答えになる（round-95・96 の後に見つかった 2 つの誤りは、どちらもこの形だった）。
- くじの日：元から鳴る風車は全部の風車で EACH 日ずつ・元から鳴らない風車は発電所ごとに REST 個（でたらめ）。3% を 4 分の 3・2% と 5% を 8 分の 1 ずつ。続く低下と、365 日で戻る低下の両方
- 隠した低下：でたらめに BLIND 個。ほかの風車の低下だけを入れた記録で、全部の窓
- 照らすのは、拾えたかの答えだけでなく、窓ごとのずれ（222 が計算した窓）・鳴った窓の集まり・まとめた警報の数の 4 段（Codex round-97 の推奨 1）。222 が全部の窓の値を持つ例（元から鳴る風車など）は 4 段とも、途中で計算をやめた例は、計算した窓のずれと答えだけ（round-98 の推奨 2）
- 1 つでも違えば、表を書かずに失敗で終わる。表と一緒に、照らした数を 直し_総当たり.json に書く（round-98 の推奨 3）
- 隠した低下は、一緒に下がる時と、1 基だけの時の両方（推奨 2）。1 つでも違えば失敗で終わる（推奨 3）
配列の読み込みと回帰の形は 221 の部品を使う。222 の部品は、答えを作る時だけに使う。
使い方：.venv/bin/python -I 実験/226_段階74の総当たり.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <出力の CSV（まだ無いもの）>
"""
import csv
import datetime as dt
import importlib.util
import json
import os
import random
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
EACH, REST, BLIND = 8, 12, 24


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


N = load("m221", "221_段階74の数え直し.py")
KEEP = {}


def every(job):
    """(raw, 発電所, 風車, 始まりの日, 低下, 続く・戻る・無し, ほかの風車の低下) → 判定する窓の全部のずれ"""
    raw, s, i, day, drop, kind, others = job
    if s not in KEEP:
        KEEP.clear()
        KEEP[s] = N.Farm(s, raw)
    F, d = KEEP[s], dt.date.fromisoformat(day)
    a, z = F.at(d), F.at(d + dt.timedelta(days=365)) if kind == "戻る" else 10 ** 12
    was, t = F.p, np.arange(len(F.p))
    if others:
        F.p = np.array(F.p, dtype=float)
        for j, b in others:
            F.p[:, j] = F.lower(t, F.p[:, j], F.at(dt.date.fromisoformat(b)), drop)
    out = {}
    try:
        own = F.p[:, i].astype(np.float64)
        if kind != "無し":
            own = np.where((t >= a) & (t < z) & (own < .97 * F.rated), own * (1 - drop), own)
        for k in range(N.PLACE[s][4]):
            x = N.month(N.PLACE[s][3], 3 * k)
            tl, te = F.pick(i, N.first(N.month(x, -12)), N.first(x))[0], F.pick(i, N.first(x), N.first(N.month(x, 6)))[0]
            xl, xe = F.table(i, tl), F.table(i, te)
            keep = ~np.isnan(xl).all(axis=0)
            out[x] = float(own[te].sum() / N.A.M.fit(xl[:, keep], own[tl]).predict(xe[:, keep]).sum() - 1)
    finally:
        F.p = was
    return out


def many(jobs):
    from multiprocessing import get_context
    with get_context("spawn").Pool(6) as pool:
        return pool.map(every, jobs, chunksize=1)


def count(site, marks):
    bell = [N.month(N.PLACE[site][3], 3 * k) in marks for k in range(N.PLACE[site][4])]
    return sum(b and not (k and bell[k - 1]) for k, b in enumerate(bell))


def main():
    raw, top, out = sys.argv[1:]
    if os.path.exists(out) or os.path.exists(os.path.splitext(out)[0] + ".json"):
        sys.exit("止める：出力が既にある")
    os.environ["OMP_NUM_THREADS"] = "1"
    Z = load("m222", "222_段階74の直し.py")
    rd = lambda f: pd.read_csv(os.path.join(top, f), dtype={"x": str, "日": str})
    B, W, D, Q, H, U, S = (rd(f) for f in ("元.csv", "いつ.csv", "直し_いつ.csv", "直し_続いた窓.csv", "直し_隠した低下.csv", "直し_自分だけ外した.csv", "解答.csv"))
    L = Z.after_table(top)
    events = json.load(open(os.path.join(top, "答え.json"), encoding="utf-8"))
    lims = {s: Z.A.limits(s, raw)[0] for s in Z.A.SITES}
    F = {k: Z.found(W, D, L, Q, B, lims, k) for k in ("続く", "戻る")}
    ring0 = {}
    for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False):
        ring0.setdefault((s, i), set())
        if e < -lims[s][i]:
            ring0[s, i].add(x)
    random.seed(226)
    days = {}
    for s, i, d, _ in F["続く"]:
        days.setdefault((s, i), set()).add(d)
    pick = [(s, i, d) for (s, i), v in days.items() if ring0[s, i] for d in random.sample(sorted(v), EACH)]
    for s in N.PLACE:
        pick += random.sample(sorted((s, i, d) for (t, i), v in days.items() if t == s and not ring0[s, i] for d in v), REST)
    jobs = [(raw, s, i, d, random.choice([.03] * 6 + [.02, .05]), k, None) for s, i, d in sorted(pick) for k in ("続く", "戻る")]
    few = sorted(random.sample(range(len(events)), BLIND), key=lambda n: events[n]["site"])
    hide = [(raw, events[n]["site"], events[n]["i"], events[n]["日"], .03, "無し", [(v["i"], v["日"]) for j, v in enumerate(events) if j != n and (v["組"], v["site"]) == (events[n]["組"], events[n]["site"])]) for n in few]
    alone = [(raw, events[n]["site"], events[n]["i"], events[n]["日"], .03, "続く", None) for n in few]
    R = many(jobs + hide + alone)
    for (_, s, *_), e in zip(jobs + hide + alone, R):                      # どの例も、判定する窓の全部に値がある（値なしを警報なしと取り違えない）
        if set(e) != set(Z.A.windows(s)) or not all(np.isfinite(v) for v in e.values()):
            raise SystemExit(f"止める：総当たりの窓が足りないか、値の無い窓がある {s}")
    rows, bad, full, windows = [], [], 0, 0
    base = {(s, i, x): e for s, i, x, e in B[["site", "i", "x", "e"]].itertuples(index=False)}
    table = lambda T_, c, key: {g: dict(zip(v["x"], v[c])) for g, v in T_.groupby(key)}
    Wm, Dm, Qm, Lm = table(W, "e", ["site", "i", "日", "低下"]), {k: table(D, k, ["site", "i", "日", "低下"]) for k in ("続く", "戻る")}, table(Q, "続く", ["site", "i", "低下"]), table(L, "戻る", ["site", "i", "日", "低下"])

    def theirs(k, s, i, d, drop):
        """222 が使う、窓ごとのずれ。計算した窓（W・D・Q・L）と、低下の影響を受けない窓（低下の始まりより前に終わる・戻る低下で学ぶ月も戻った後）だけ"""
        out, t0 = {}, np.datetime64(d, "D")
        for x in Z.A.windows(s):
            m = np.datetime64(x, "M")
            if Z.A.day(m + 6) <= t0 or k == "戻る" and Z.A.day(m - 12) >= t0 + 365:
                out[x] = base[s, i, x]
        out.update({x: e for x, e in Wm.get((s, i, d, drop), {}).items() if k == "続く" or not Z.late(x, d)})
        out.update(Dm[k].get((s, i, d, drop), {}))
        out.update({x: Qm[s, i, drop][x] for x in Z.rest(s, d)} if k == "続く" else Lm.get((s, i, d, drop), {}))
        return out
    for (_, s, i, d, drop, k, _), e in zip(jobs, R):
        t = -lims[s][i]
        # 1. 窓ごとのずれ
        for x, v in theirs(k, s, i, d, drop).items():
            windows += 1
            if not abs(v - e[x]) <= 1e-9:                                # 値なし（NaN）も違いに数える
                bad.append({"種類": k, "発電所": s, "風車": i, "日": d, "低下": drop, "窓": x, "総当たり": e[x], "222": v})
        # 2〜4. 鳴った窓の集まり・まとめた数・答え
        th = theirs(k, s, i, d, drop)
        if set(th) == set(e):                                               # 222 が全部の窓の値を持つ時は、集まりと数も比べる
            full += 1
            a, b = {x for x, v in e.items() if v < t}, {x for x, v in th.items() if v < t}
            if a != b or count(s, a) != Z.C.merge([(i, x) for x in a]) or count(s, ring0[s, i]) != Z.C.merge([(i, x) for x in ring0[s, i]]):     # まとめた数は、222 が使う merge と、この中の count を比べる
                bad.append({"種類": k, "発電所": s, "風車": i, "日": d, "低下": drop, "鳴った窓": sorted(a ^ b), "まとめた数": [count(s, a), count(s, b)]})
        brute, mine = count(s, {x for x, v in e.items() if v < t}) > count(s, ring0[s, i]), bool(F[k][s, i, d, drop])
        rows.append({"種類": k, "発電所": s, "風車": i, "日": d, "低下": drop, "元から鳴る": int(bool(ring0[s, i])), "総当たり": int(brute), "222": int(mine)})
        if brute != mine:
            bad.append(rows[-1])
    solved = {}
    for k, s, i, x, e in S[["組", "site", "i", "x", "e"]].itertuples(index=False):
        solved.setdefault((k, s, i), {})[x] = e
    P = Z.hidden(H, S, U, Q, B, lims, events)
    for n, e in zip(few, R[len(jobs) + len(hide):]):                         # 1 基だけの時
        v = events[n]
        s, i = v["site"], v["i"]
        brute = count(s, {x for x, w in e.items() if w < -lims[s][i]}) > count(s, ring0[s, i])
        rows.append({"種類": "隠した・1 基だけ", "発電所": s, "風車": i, "日": v["日"], "低下": .03, "元から鳴る": int(bool(ring0[s, i])), "総当たり": int(brute), "222": int(P[n][1])})
        if brute != P[n][1]:
            bad.append(rows[-1])
    for n, e in zip(few, R[len(jobs):len(jobs) + len(hide)]):
        v = events[n]
        s, i = v["site"], v["i"]
        t = -lims[s][i]
        brute = count(s, {x for x, w in solved[v["組"], s, i].items() if w < t}) > count(s, {x for x, w in e.items() if w < t})
        rows.append({"種類": "隠した", "発電所": s, "風車": i, "日": v["日"], "低下": .03, "元から鳴る": int(bool(ring0[s, i])), "総当たり": int(brute), "222": int(P[n][0])})
        if brute != P[n][0]:
            bad.append(rows[-1])
    if bad or not rows:
        for b in bad[:20]:
            print("違う", b)
        raise SystemExit(f"止める：総当たりと違う {len(bad)}（表は書かない）")
    json.dump({"例": len(rows), "同じ": len(rows), "照らした窓": windows, "窓のずれの違い": 0, "集まりと数まで比べた例": full}, open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8"), ensure_ascii=False)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    for b in bad[:20]:
        print("違う", b)
    for k in ("続く", "戻る", "隠した", "隠した・1 基だけ"):
        for g in (1, 0):
            q = [r for r in rows if r["種類"] == k and r["元から鳴る"] == g]
            print(k, "元から鳴る風車" if g else "ほかの風車", "拾えた", sum(r["総当たり"] for r in q), "/", len(q), "・222 と同じ", sum(r["総当たり"] == r["222"] for r in q))
    print(f"総当たり：{len(rows) - sum('窓' not in b for b in bad)}/{len(rows)} が同じ・違い {len(bad)}（うち窓のずれ {sum('窓' in b for b in bad)}）・照らした窓 {windows}・集まりと数まで比べた例 {full}・当てはめ {sum(len(e) for e in R)} 回")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
