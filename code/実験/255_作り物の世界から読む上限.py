"""段階 80：作り物の世界で、低下がある率で起きる時に、警報が何件鳴るかの表を作る（取り決めの 5c 節。試しの後に直した決め方）。
問い：実際に鳴った警報の数（陸上 8 件・4 か所 9 件）以下になる割合が、率ごとにいくつか。上限より高い率の全部で 5% 以下なら、「それだけしか鳴らなかった」ことから、その率を否定できる。
世界は 250 と同じ作り。ただし洋上も入れる（定格より下の発電量の割合は、陸上 0.85・洋上 0.57＝段階 27）。警報の数え方は 2 つ：
- 全部：揺れだけで鳴った分も入れる（実際の 8 件・9 件と同じ数え方）
- 増えた分：同じ揺れで低下の無い時より、増えた数だけ（警報が全部本物だった、という公開文書の置き方に合う、厳しい側）
使い方：.venv/bin/python -I 実験/255_作り物の世界から読む上限.py <結果/生 のフォルダ> <出力の JSON（まだ無いもの）> [1 通りの回数]
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m250", os.path.join(HERE, "250_作り物の世界で上限を試す.py"))
W = importlib.util.module_from_spec(s)
s.loader.exec_module(W)
A, F, Z = W.A, W.F, W.Z
LOW = {"Hill": .85, "Pen": .85, "Kel": .85, "Ama": .57}
RATES = (.02, .03, .04, .05, .06, .07, .08, .1, .12, .15, .18, .2, .23, .26, .3, .35, .4, .5, .6, .7, .85, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0)
BELLS, TIMES, SEED = {"陸上 3 か所": 8, "4 か所": 9}, 1000, 8300


def bells(rg, geo, lims, L, d, lam):
    """世界 1 つの、発電所ごとの (警報の全部, 低下で増えた分)"""
    out = {}
    for site, (m, e6, l0, _, end) in geo.items():
        lim, o = lims[site], l0[0]
        T = len(lim)
        q = rg.normal(size=(T, len(m) + 1))
        e = (q[:, 1:] + q[:, :-1]) / 2 ** .5 * (lim / W.Z99)[:, None]
        low = np.zeros((T, end - o + 1))                                    # 始まりで ＋1・終わりで −1 → 足し上げて、下がっている日
        for i, n in enumerate(rg.poisson(np.asarray(lam[site]) * end / 365.25)):
            t = rg.integers(0, end, n) - o
            np.add.at(low[i], t, 1)
            np.add.at(low[i], np.minimum(t + L, end - o) if L else np.full(n, end - o), -1)
        c = np.concatenate([np.zeros((T, 1)), np.cumsum(np.cumsum(low, 1)[:, :-1] > 0, 1)], 1)
        part = lambda a, z: (c[:, z - o] - c[:, a - o]) / (z - a)
        now = W.runs(e - LOW[site] * d * part(m, e6) + LOW[site] * d * part(l0, m) < -lim[:, None])
        out[site] = int(now.sum()), int((now - W.runs(e < -lim[:, None])).sum())
    return out


def case(job):
    L, d, r, kind, times, lims, n = job
    rg, geo = np.random.default_rng([SEED, n]), {s: W.frame(s) for s in lims}
    k = {p: ([], []) for p in BELLS}
    for _ in range(times):
        b = bells(rg, geo, lims, L, d, {s: (np.full(len(v), r) if kind == "同じ" else rg.exponential(r, len(v))) for s, v in lims.items()})
        for p in BELLS:
            for w in (0, 1):
                k[p][w].append(sum(b[s][w] for s in lims if p == "4 か所" or s in Z.LAND))
    return {"長さ": L, "低下": d, "率": r, "率の形": kind, **{p: {"全部": float(np.mean(np.array(v[0]) <= BELLS[p])), "増えた分": float(np.mean(np.array(v[1]) <= BELLS[p])), "警報の真ん中": float(np.median(v[0]))} for p, v in k.items()}}


def main():
    raw, out, *n = sys.argv[1:]
    if os.path.exists(out):
        sys.exit("止める：出力が既にある")
    times = int(n[0]) if n else TIMES
    lims = {s: A.limits(s, raw)[0].sort_index().to_numpy(float) for s in A.SITES}
    cases = [(L, d, r, kind) for L in F.LENGTHS for d in F.SIZES for r in RATES for kind in W.KINDS]
    with get_context("spawn").Pool(6) as p:
        R = p.map(case, [(*c, times, lims, j) for j, c in enumerate(cases)], chunksize=4)
    json.dump({"警報": BELLS, "回": times, "種": SEED, "率": RATES, "場合": R}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print("書いた", len(R))


if __name__ == "__main__":
    main()
