"""段階 80・結果の後の確かめ（Codex round-114 の重大 3）：作り物の世界は、低下が無い時に、実際より多く警報を鳴らしていないか。発電所ごとに比べる。
255 の「全部」の数え方は、揺れだけで鳴る警報も数える。揺れだけの警報が実際より多い世界なら、「実際の数以下」になりにくく、札が通りやすくなる。
やること
1. 本物：段階 74 の元の窓（元.csv）で、窓の数・鳴った窓・まとめた警報・ずれ ÷ 閾値の散らばり（SD）・隣の窓との相関
2. 低下の無い世界（255 と同じ揺れ）：発電所ごとの、まとめた警報の数の分布と、実際の数以下・以上になる割合
3. 揺れの大きさを、発電所ごとの実際の SD に合わせた世界でも、2 と同じ数を出す
4. 選んだ発電所だけ、揺れを実際の SD に合わせて（ほかは 255 と同じ）、255 と同じ率の表を作り、249 の決め方のまま札を付ける。選ぶのは、2 で世界の警報が実際より多すぎた所（洋上）だけ＝結果を見た後に決めた
本物の低下があれば、実際の SD には、その分も入っている（揺れを大きめに見る側）。
使い方：.venv/bin/python -I 実験/256_揺れだけの世界を実際と比べる.py 比べる <結果/生 のフォルダ> <段階 74 の出力フォルダ> <出力の JSON（まだ無いもの）>
　　　　.venv/bin/python -I 実験/256_揺れだけの世界を実際と比べる.py 表 <結果/生 のフォルダ> <比べるの JSON> <出力の JSON（まだ無いもの）> <揺れを合わせる発電所（例 Ama。コンマで区切る）> [1 通りの回数]
　　　　.venv/bin/python -I 実験/256_揺れだけの世界を実際と比べる.py 札 <面.json> <率の表の JSON> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m255", os.path.join(HERE, "255_作り物の世界から読む上限.py"))
Q = importlib.util.module_from_spec(s)
s.loader.exec_module(Q)
W, A, F, Z = Q.W, Q.A, Q.F, Q.Z
NULL, SEED = 20000, 8400


def noise(rg, sig, X):
    """揺れだけの窓のずれ（255 と同じ引き方。sig＝風車ごとの大きさ）"""
    q = rg.normal(size=(len(sig), X + 1))
    return (q[:, 1:] + q[:, :-1]) / 2 ** .5 * sig[:, None]


def real(B, lims):
    """本物の窓：発電所ごとの、窓の数・鳴った窓・まとめた警報・ずれ ÷ 閾値の SD・隣の窓との相関"""
    out = {}
    for site, lim in lims.items():
        g = B[B["site"] == site].pivot(index="i", columns="x", values="e").sort_index().sort_index(axis=1).to_numpy(float)
        if g.shape != (len(lim), len(A.windows(site))) or not np.isfinite(g).all():
            sys.exit(f"止める：{site} の窓がそろっていない {g.shape}")
        r = g / lim[:, None]
        a, b = r[:, 1:].ravel(), r[:, :-1].ravel()
        out[site] = {"風車": len(lim), "窓": int(g.size), "鳴った窓": int((r < -1).sum()), "警報": int(W.runs(r < -1).sum()), "平均": float(r.mean()), "SD": float(r.std(ddof=1)), "隣との相関": float(np.corrcoef(a, b)[0, 1])}
    return out


def null(rg, lims, sig, T, times):
    """低下の無い世界を times 回。発電所ごとの警報の数（times 個）"""
    return {s: np.array([int(W.runs(noise(rg, sig[s], T[s]) < -lims[s][:, None]).sum()) for _ in range(times)]) for s in lims}


def bells(rg, geo, lims, sig, L, d, lam):
    """255 の bells と同じ世界。揺れの大きさだけを sig で渡す"""
    out = {}
    for site, (m, e6, l0, _, end) in geo.items():
        lim, o, T = lims[site], l0[0], len(lims[site])
        e = noise(rg, sig[site], len(m))
        low = np.zeros((T, end - o + 1))
        for i, n in enumerate(rg.poisson(np.asarray(lam[site]) * end / 365.25)):
            t = rg.integers(0, end, n) - o
            np.add.at(low[i], t, 1)
            np.add.at(low[i], np.minimum(t + L, end - o) if L else np.full(n, end - o), -1)
        c = np.concatenate([np.zeros((T, 1)), np.cumsum(np.cumsum(low, 1)[:, :-1] > 0, 1)], 1)
        part = lambda a, z: (c[:, z - o] - c[:, a - o]) / (z - a)
        now = W.runs(e - Q.LOW[site] * d * part(m, e6) + Q.LOW[site] * d * part(l0, m) < -lim[:, None])
        out[site] = int(now.sum()), int((now - W.runs(e < -lim[:, None])).sum())
    return out


def case(job):
    L, d, r, kind, times, lims, sig, seed, n = job
    rg, geo = np.random.default_rng([seed, n]), {s: W.frame(s) for s in lims}
    k = {p: ([], []) for p in Q.BELLS}
    for _ in range(times):
        b = bells(rg, geo, lims, sig, L, d, {s: (np.full(len(v), r) if kind == "同じ" else rg.exponential(r, len(v))) for s, v in lims.items()})
        for p in Q.BELLS:
            for w in (0, 1):
                k[p][w].append(sum(b[s][w] for s in lims if p == "4 か所" or s in Z.LAND))
    return {"長さ": L, "低下": d, "率": r, "率の形": kind, **{p: {"全部": float(np.mean(np.array(v[0]) <= Q.BELLS[p])), "増えた分": float(np.mean(np.array(v[1]) <= Q.BELLS[p])), "警報の真ん中": float(np.median(v[0]))} for p, v in k.items()}}


def tags(face, V):
    """升目ごと・まとめ方ごと・数え方ごとの、249 の決め方の札と、世界から読んだ上限"""
    out = {}
    for L in F.LENGTHS:
        for d in F.SIZES:
            name = f"{d * 100:g}%・{L or '終わりまで'}"
            for p in Q.BELLS:
                top = face["升目"][name]["上限"][p]["上限（1 基 1 年あたり）"]
                for how in ("全部", "増えた分"):
                    c = F.chance(V, L, d, p, how)
                    out[f"{name}｜{p}｜{how}"] = {"上限": top, **F.tag(c, top), "世界から読んだ上限": F.world_limit(c)}
    return out


def main():
    what, raw, src, out, *n = sys.argv[1:]
    if os.path.exists(out):
        sys.exit("止める：出力が既にある")
    if what == "札":
        T = tags(json.load(open(raw, encoding="utf-8")), json.load(open(src, encoding="utf-8")))
        json.dump(T, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        for p in Q.BELLS:
            for how in ("全部", "増えた分"):
                v = [t for k, t in T.items() if k.endswith(f"｜{p}｜{how}")]
                print(p, how, "上限", sum(t["札"] == "上限" and not t["境目"] for t in v), "境目", sum(t["境目"] for t in v), "参考", sum(t["札"] == "参考" for t in v))
        return
    lims = {s: A.limits(s, raw)[0].sort_index().to_numpy(float) for s in A.SITES}
    if what == "比べる":
        R = real(pd.read_csv(os.path.join(src, "元.csv")), lims)
        T = {s: len(A.windows(s)) for s in lims}
        rg, J = np.random.default_rng(SEED), {"本物": R}
        for t, sig in (("255 と同じ揺れ（閾値 ÷ 2.33）", {s: v / W.Z99 for s, v in lims.items()}), ("揺れを実際の SD に合わせる", {s: v * R[s]["SD"] for s, v in lims.items()})):
            k = null(rg, lims, sig, T, NULL)
            k["陸上 3 か所"], k["4 か所"] = sum(k[s] for s in Z.LAND), sum(k[s] for s in lims)
            see = {**{s: R[s]["警報"] for s in lims}, "陸上 3 か所": sum(R[s]["警報"] for s in Z.LAND), "4 か所": sum(R[s]["警報"] for s in lims)}
            J[t] = {s: {"警報の平均": float(v.mean()), "実際": see[s], "実際以下の割合": float((v <= see[s]).mean()), "実際以上の割合": float((v >= see[s]).mean())} for s, v in k.items()}
        json.dump(J, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(json.dumps(J, ensure_ascii=False, indent=1))
        return
    sd = {s: v["SD"] for s, v in json.load(open(src, encoding="utf-8"))["本物"].items()}
    fit = n[0].split(",")
    if not set(fit) <= set(lims):
        sys.exit("止める：発電所の名前が違う")
    times, sig = int(n[1]) if len(n) > 1 else Q.TIMES, {s: v * sd[s] if s in fit else v / W.Z99 for s, v in lims.items()}
    cases = [(L, d, r, kind) for L in F.LENGTHS for d in F.SIZES for r in Q.RATES for kind in W.KINDS]
    with get_context("spawn").Pool(6) as p:
        R = p.map(case, [(*c, times, lims, sig, SEED + 1, j) for j, c in enumerate(cases)], chunksize=4)
    json.dump({"警報": Q.BELLS, "回": times, "種": SEED + 1, "率": Q.RATES, "揺れの SD ÷ 閾値": {s: sd[s] if s in fit else 1 / W.Z99 for s in lims}, "揺れを合わせた発電所": fit, "場合": R}, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print("書いた", len(R))


if __name__ == "__main__":
    main()
