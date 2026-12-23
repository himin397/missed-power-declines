"""段階 70 の数え直し：206 を使わず、①月ごとの表を、抜き取りで配列から作り直す ②表から、β・片側 p・割合・k80・判定の全部を、別の解き方で出し直し、JSON と構造ごと 1e-9 で比べる。
  くじ（組み分け・予定・札の入れ替え）は、取り決めた種と引き方から別に作る（引き方そのものは 206 と同じ決まり）。β は、重みを掛けた直交行列で風車と月の分を除いてから割る（206 は、除く行列 M を先に作る）
  抜き取り：判定に使う n の「くじ」の組から、発電所 × 始まりごとに 2 組を全部の風車で。残りの条件（始まり × n × 選び方）は、1 組の 3 基。**抜き取りなので、残りの当てはめは出し直していない**
使い方：.venv/bin/python -I 実験/207_段階70の数え直し.py <判定の JSON> 表だけ <計算の CSV…> ／ … <判定の JSON> <結果/生> <計算の CSV…>"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import csv
import importlib.util
import json
import math
import statistics
import sys
from collections import defaultdict
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def part(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C = part("kurabe", "kurabe.py")
PEN = [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
FARM = {"Hill": (21, ["2016-01", "2017-01", "2018-01", "2018-09"], [4, 8, 12, 16], 8, 12, 30, 20), "Pen": (14, ["2018-07", "2019-07", "2020-07", "2021-01"], [4, 7, 10], 7, 12, 30, 20), "Amalia": (60, ["2009-01", "2010-01", "2011-01", "2012-10"], [8, 24, 48], 24, 4, 4, 0)}
ORDER = ["Amalia", "Hill", "Pen"]                                         # 種に入れる発電所の番号（名前の順）
WHEN = {("一斉", 24): [12], ("2 回", 24): [8, 16], ("4 回", 24): [5, 10, 14, 19], ("一斉", 12): [6], ("2 回", 12): [4, 8], ("4 回", 12): [2, 5, 7, 10]}
UP = [0, .5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8]
FAIR = "比べられるか（何も無い時に鳴る割合が 10% 以下）"


def places(site):
    path, col = {"Hill": ("段階14_HillOfTowie/Hill_of_Towie_turbine_metadata.csv", "Turbine Name"), "Pen": ("段階16_別の発電所/Penmanshiel_WT_static.csv", "Title")}[site]
    P = {}
    for r in csv.DictReader(open(os.path.join(HERE, "..", "参考", path), encoding="utf-8-sig")):
        if r[col]:
            P[int("".join(c for c in r[col][-2:] if c.isdigit()))] = math.radians(float(r["Latitude"])), math.radians(float(r["Longitude"]))
    keys = sorted(P) if site == "Hill" else PEN

    def far(a, b):
        (p, q), (u, v) = P[a], P[b]
        return 2 * math.asin(math.sqrt(math.sin((p - u) / 2) ** 2 + math.cos(p) * math.cos(u) * math.sin((q - v) / 2) ** 2))
    return [[far(a, b) for b in keys] for a in keys]


def lots(site):
    """{(始まり, n, 選び方, 組): 直す風車}"""
    N, begins, ns, main, sets, more, close = FARM[site]
    D, out = places(site) if close else None, {}
    for a, b in enumerate(begins):
        for n in ns:
            for k in range(more if n == main else sets):
                g = np.random.default_rng([70, ORDER.index(site), a, n, k])
                out[b, n, "くじ", k] = sorted(int(x) for x in g.choice(N, n, replace=False))
                if n == main and k < close:
                    c = int(g.integers(N))
                    out[b, n, "近い所から", k] = sorted(sorted(range(N), key=lambda j: (D[c][j], j))[:n])
    return out


def read(paths):
    """{(発電所, 始まり, n, 選び方, 組): {(風車, 月): (行, 実際, 見込み, 低い)}}・{…: {風車: (直す, 学んだ行)}}"""
    V, who = defaultdict(dict), defaultdict(dict)
    for p in paths:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            k = r["発電所"], r["始まり"], int(r["n"]), r["選び方"], int(r["組"])
            c = int(r["風車"]), int(r["月"])
            v = tuple(float(r[q]) for q in ("行", "実際", "見込み", "低い"))
            if c in V[k] or not all(map(math.isfinite, v)):
                raise SystemExit(f"止める：行の重なりか、値の無い行 {k} {c}")
            V[k][c] = v
            if who[k].setdefault(c[0], (int(r["直す"]), int(r["学んだ行"]))) != (int(r["直す"]), int(r["学んだ行"])):
                raise SystemExit(f"止める：同じ風車の印が違う {k} {c}")
    want = {(s, *q): set(t) for s in dict.fromkeys(k[0] for k in V) for q, t in lots(s).items()}
    if set(V) != set(want) or any(set(V[k]) != {(i, m) for i in range(FARM[k[0]][0]) for m in range(24)} or {i for i, (t, _) in who[k].items() if t} != want[k] for k in want):
        raise SystemExit("止める：表の組が、別に作った組と違う")
    return V, who


def solve(job):
    """1 つの組：{(長さ, 分け方): [(上がりごとの片側 p, 推定に出る割合, 何も入れない時の推定) か None…]}"""
    key, cells, team = job
    N, begins = FARM[key[0]][0], FARM[key[0]][1]
    g0 = np.random.default_rng([70, N])
    shuffle = [list(range(N))] + [g0.permutation(N).tolist() for _ in range(999)]
    out = {}
    for L in (24, 12):
        use = [(i, m) for i in range(N) for m in range(L) if cells[i, m][0] >= 432]
        F = np.array([cells[q][2] for q in use])
        e = np.array([cells[q][1] / cells[q][2] - 1 for q in use])
        s = np.array([cells[q][3] / cells[q][1] for q in use])
        root = np.sqrt(F / F.mean())
        Z = np.array([[float(i == a) for a in range(N)] + [float(m == b) for b in range(L)] for i, m in use]) * root[:, None]
        u, d, _ = np.linalg.svd(Z, full_matrices=False)
        U = u[:, d > d[0] * 1e-10]                                        # 風車と月の分が張る空間
        clean = lambda v: v * root - U @ (U.T @ (v * root))
        for name in ("一斉", "2 回", "4 回"):
            when = WHEN[name, L]
            g = np.random.default_rng([70, 1, ORDER.index(key[0]), begins.index(key[1]), key[2], key[4], int(key[3] == "くじ"), L, len(when)])
            got = []
            for _ in range(1 if len(when) == 1 else 5):
                at = {i: L for i in range(N)}
                for j, i in enumerate(g.permutation(team)):
                    at[int(i)] = when[j * len(when) // len(team)]
                X = (np.array([m for _, m in use])[:, None] >= np.array([[at[q] for q in p] for p in shuffle]).T[[i for i, _ in use]]).astype(float)
                W = X * root[:, None]
                W = W - U @ (U.T @ W)
                size = (W ** 2).sum(0)
                ok = size > 1e-9
                if not ok[0]:
                    got.append(None)
                    continue
                base, push = clean(e) @ W[:, ok] / size[ok], clean((1 + e) * s * X[:, 0]) @ W[:, ok] / size[ok]
                got.append(([float(np.mean(base + k / 100 * push - base[0] - k / 100 * push[0] >= -1e-12)) for k in UP], float(push[0]), float(base[0])))
            out[L, name] = got, len(use) / (N * L)
    return key, out


def k80(rate):
    for j, v in enumerate(rate):
        if v >= .8:
            return float(UP[0]) if j == 0 else UP[j] - (UP[j] - UP[j - 1]) * (v - .8) / (v - rate[j - 1])
    return None


def may(a, b, up):
    """（一斉 a・4 回 b）の差が条件を満たすかの、ありうる答えの集まり。None＝8% より大きい、どの値でもありうる。up＝False は「0.3 以上小さい」・True は「0.3 以上大きい」"""
    if up:                                                                   # 4 回が大きいか、は、入れ替えて同じ問いにする
        return may(b, a, False)
    if a is not None and b is not None:
        return {a - b >= .3 - 1e-9}
    if b is None:
        return {False} if a is not None else {True, False}                   # 4 回だけ届かない：必ず 4 回の方が大きい／両方：どちらもありうる
    return {True} if 8.0 - b >= .3 - 1e-9 else {True, False}                 # 一斉だけ届かない：8% との差で足りれば必ず・足りなければ分からない


def answer(pairs, still, up):
    A = [may(a, b, up) for a, b in pairs] + [{(s if up else -s) >= .3 - 1e-9} for s in still]
    return False if {False} in A else None if {True, False} in A else True


def rebuild(V, who):
    with get_context("spawn").Pool(6) as p:
        S = dict(p.imap_unordered(solve, [(k, v, sorted(i for i, (t, _) in who[k].items() if t)) for k, v in V.items()], chunksize=2))
    R = {}
    for k in sorted(S, key=lambda k: (list(FARM).index(k[0]), k[1:])):
        R.setdefault(k[0], {}).setdefault(f"{k[2]} 基・{k[3]}", {})
    for site in R:
        for name in R[site]:
            n, how = int(name.split(" ")[0]), name.split("・")[1]
            mine = {k: v for k, v in S.items() if k[0] == site and k[2] == n and k[3] == how}
            for L in (24, 12):
                for d in ("一斉", "2 回", "4 回"):
                    flat = [(k[1], x) for k, v in mine.items() for x in v[L, d][0]]
                    full = [v[L, d][1] for k, v in mine.items() for x in v[L, d][0] if x is not None]
                    live = [(b, x) for b, x in flat if x is not None]
                    share = lambda q: [sum(x[0][j] <= .05 for _, x in q) / len(q) for j in range(len(UP))]
                    at0, gain = [x[2] for _, x in live], statistics.median(x[1] for _, x in live)
                    calm = lambda q: 100 * (statistics.NormalDist().inv_cdf(.95) + statistics.NormalDist().inv_cdf(.8)) * statistics.pstdev(q) / gain
                    R[site][name].setdefault(f"{L} か月", {})[d] = {"数えた予定": len(live), "数えられなかった予定": len(flat) - len(live), "上がりごとの「言える」割合": share(live), "k80 %": k80(share(live)), "始まりごとの k80 %": {b: k80(share([q for q in live if q[0] == b])) for b in FARM[site][1]},
                                                                 FAIR: share(live)[0] <= .10, "散らばりからの k80 %": calm(at0), "始まりごとの、散らばりからの k80 %": {b: calm([x[2] for c, x in live if c == b]) for b in FARM[site][1]},
                                                                 "入れた上がりが推定に出る割合（中央値）": gain, "何も入れない時の推定の平均と SD %": [100 * statistics.fmean(at0), 100 * statistics.pstdev(at0)], "使えた（風車・月）の割合": statistics.fmean(full)}
    if not {"Hill", "Pen"} <= set(R):
        raise SystemExit("止める：判定に使う 2 か所がそろっていない")
    q = {s: R[s][f"{FARM[s][3]} 基・くじ"]["24 か月"] for s in ("Hill", "Pen")}
    top = lambda v: 100.0 if v["k80 %"] is None else v["k80 %"]
    P = {s: (v["一斉"]["k80 %"], v["4 回"]["k80 %"]) for s, v in q.items()}
    gap, one = {s: y - x if x is not None and y is not None else None for s, (x, y) in P.items()}, {s: top(v["一斉"]) for s, v in q.items()}
    fair, both = {s: v["一斉"][FAIR] for s, v in q.items()}, {s: v["一斉"][FAIR] and v["4 回"][FAIR] for s, v in q.items()}
    still = {s: v["4 回"]["散らばりからの k80 %"] - v["一斉"]["散らばりからの k80 %"] for s, v in q.items()}
    yes = lambda c, v: v if all(c.values()) else None
    less, more = (answer(list(P.values()), list(still.values()), up) for up in (False, True))
    return {"上がりのきざみ %": [float(u) for u in UP], "発電所ごと": R, "判定": {
        "1. 4 回に分ける方が、一斉より小さい上がりを確かめられるか（k80 の差が、数えた値でも散らばりからの値でも −0.3 ポイント以下・2 か所とも）": yes(both, less), "1 の差（4 回 − 一斉・ポイント・数えた値）": gap, "1 の差（同・散らばりからの値）": still, "_1 の反対（一斉の方が、どちらの値でも 2 か所とも 0.3 以上小さい）": yes(both, more),
        "_1 の境目（数えた値の差が −0.4〜−0.2）": {s: v is not None and -.4 <= v <= -.2 for s, v in gap.items()}, "2. 一斉・24 か月で、2.2% の上がりが 8 割見えるか（2 か所とも）": yes(fair, max(one.values()) <= 2.2 + 1e-9), "2 の k80 %（8% を越える時は 100）": one, "_2 の境目（2.0〜2.4%）": {s: 2.0 <= v <= 2.4 for s, v in one.items()}, "_比べられるか": {"一斉": fair, "一斉と 4 回": both}}}


# ---------- 配列から ----------
W = {}


def open_site(raw, site):
    hs = part("hs", "hot_suitei.py")
    if site == "Amalia":
        f = os.path.join(raw, "段階27", "配列")
        p, ok, yaw, zero, rated = *(np.load(os.path.join(f, n + ".npy")) for n in ("power", "ok_主", "yaw")), "2008-01-01", 2000
    else:
        f, a, b, rated = (os.path.join(raw, "段階14", "配列2"), 2016, 2021, 2300) if site == "Hill" else (os.path.join(raw, "段階17", "配列_Pen2"), 2018, 2023, 2050)
        z = [np.load(os.path.join(f, f"{y}.npz")) for y in range(a, b + 1)]
        p, ok, yaw, zero = *(np.concatenate([v[k] for v in z]) for k in ("power", "ok", "yaw")), f"{a}-01-01"
    last = {"Hill": "2021-09-01", "Pen": "2024-01-01", "Amalia": "2015-10-01"}[site]
    t = np.datetime64(zero + "T00:00") + np.arange(len(ok)) * np.timedelta64(10, "m")
    k = t < np.datetime64(last)
    W.update(p=p[k], ok=ok[k], t=t[k], d=hs.farm_direction(yaw[k], ok[k]).round(6), rated=rated)


def again(job):
    """1 つの組の 1 基の、24 か月の（行, 実際, 見込み, 低い）と、学んだ行の数"""
    from sklearn.ensemble import HistGradientBoostingRegressor
    key, i, team = job
    J = [j for j in range(W["ok"].shape[1]) if j not in team and j != i]
    b = np.datetime64(key[1], "M")
    seen = np.where(W["ok"][:, J], W["p"][:, J], np.nan)
    good = W["ok"][:, i] & np.isfinite(W["d"]) & (2 * np.isfinite(seen).sum(1) >= len(J))
    mon = W["t"].astype("datetime64[M]")
    form = lambda k: np.column_stack([seen[k], np.sin(np.deg2rad(W["d"][k])), np.cos(np.deg2rad(W["d"][k])), np.nanmedian(seen[k], 1)])
    L, E = np.flatnonzero(good & (mon >= b) & (mon < b + 12)), np.flatnonzero(good & (mon >= b + 12) & (mon < b + 36))
    if len(L) < 432 or not len(E):
        return key, i, len(L), {str(m): [0.0] * 4 for m in range(24)}
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(form(L), W["p"][L, i].astype(float)).predict(form(E))
    out = {}
    for m in range(24):
        k = mon[E] == b + 12 + m
        v = W["p"][E[k], i].astype(float)
        low = v < .97 * W["rated"]
        out[str(m)] = [float(k.sum()), float(v.sum()), float(f[k].sum()), float(v[low].sum())]
        if len(v):                                                        # 入れる式の確かめ：10 分の行に直接 3% を掛けて合計し直したずれと、月の合計から出すずれが同じか
            direct, formula = np.where(low, 1.03 * v, v).sum() / f[k].sum() - 1, (1 + (out[str(m)][1] / out[str(m)][2] - 1)) * (1 + .03 * out[str(m)][3] / out[str(m)][1]) - 1
            if abs(direct - formula) > 1e-9:
                raise SystemExit(f"止める：上がりの入れ方が、行に直接掛けた値と違う {key} {i} {m}")
    return key, i, len(L), out


def refit(V, who, raw):
    bad, n = [], 0
    for site in dict.fromkeys(k[0] for k in V):
        N, begins, ns, main, sets, more, _ = FARM[site]
        g, J = np.random.default_rng(7), []
        for b in begins:
            for k in sorted(g.choice(more, 2, replace=False)):
                J += [((site, b, main, "くじ", int(k)), i) for i in range(N)]
            for m, how in sorted({(k[2], k[3]) for k in V if k[0] == site} - {(main, "くじ")}):
                J += [((site, b, m, how, int(g.integers(sets))), int(i)) for i in g.choice(N, 3, replace=False)]
        J = [(k, i, [x for x, (t, _) in who[k].items() if t]) for k, i in J]
        with get_context("spawn").Pool(6, open_site, (raw, site)) as p:
            for k, i, learnt, v in p.imap_unordered(again, J, chunksize=2):
                x, c = C.compare([who[k][i][1], {str(m): list(V[k][i, m]) for m in range(24)}], [learnt, v], 1e-9, f"{k} {i}")
                x = [q for q in x if not (isinstance(q[1], float) and isinstance(q[2], float) and abs(q[1] - q[2]) <= 1e-9 * abs(q[1]))]      # 発電量の合計は大きいので、割合で 1e-9
                bad, n = bad + x, n + c
        print(site, "当てはめのやり直し", len(J), "基ぶん", flush=True)
    return bad, n


def main():
    out, mode, *paths = sys.argv[1:]
    V, who = read(paths)
    bad, n = C.compare(json.load(open(out, encoding="utf-8")), rebuild(V, who))
    if mode != "表だけ":
        x, c = refit(V, who, mode)
        bad, n = bad + x, n + c
    print(f"数え直し：{n - len(bad)}/{n} が同じ", bad[:5])
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    main()
