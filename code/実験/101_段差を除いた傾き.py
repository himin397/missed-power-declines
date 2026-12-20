"""段階 25：自分の風速計から見込んだ出力とのずれ（10 日ごと・36 か月の窓）から、風車ごとに段差を除いた傾き（年あたり）を出し、発電所の中央値を見る。
使い方（.venv/bin/python -I 実験/101_段差を除いた傾き.py に続けて）：
  計算 <気象のフォルダ> <発電所> <配列のフォルダ> <10 日ごとの値の CSV（まだ無いもの）>
  判定 <出力の JSON（まだ無いもの）> <Hill の CSV> <Pen の CSV> <Kel の CSV>
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C = load("m92", "92_自分の風速計を物差しにする.py")
A, P, SITES = C.A, C.P, C.SITES
LONG, STEP, BLOCK, FOLDS, LEAST, DAY = 36, 6, 10, 5, 200, 144
BIG, CUT, MOST, EDGE, HAVE = 0.02, 0.20, 2, 9, 0.6                   # 段差の大きさ・残りのばらつきの減り・最大の数・離すまとまりの数（90 日）・値のあるまとまりの割合
RATES = (0.0, 0.005, 0.010, 0.016)


def init(*a):
    C.init(*a)


def windows(site):
    a, z = (np.datetime64(v, "M") for v in A.SPAN[site])
    out = []
    while a + LONG <= z:
        out.append(str(a))
        a += STEP
    return out


def blocks(job):
    """10 日ごとの（実際の合計 ÷ 見込みの合計 −1）。見込みは、そのまとまりを含む 1/5 を除いて学ぶ（段階 24 の信号 A と同じ作り）"""
    i, b = job
    G = C.G
    t = C.rows(b, LONG, i)
    s = int((np.datetime64(b, "M").astype("datetime64[D]") - np.datetime64(f"{G['first']}-01-01", "D")).astype(int)) * DAY
    e = int(((np.datetime64(b, "M") + LONG).astype("datetime64[D]") - np.datetime64(f"{G['first']}-01-01", "D")).astype(int)) * DAY
    rho, turn = G["common"][t, 0], G["common"][t, 1:]
    x, y = np.column_stack([G["wind"][t, i] * np.cbrt(rho / 1.225), turn]), G["power"][t, i].astype(float)
    k, n = (t - s) // (DAY * BLOCK), -(-(e - s) // (DAY * BLOCK))
    f = np.full(len(t), np.nan)
    for q in range(FOLDS):
        o = k % FOLDS == q
        if o.any() and (~o).sum() >= C.LEAST:
            f[o] = A.fit(x[~o], y[~o]).predict(x[o])
    cnt = np.bincount(k, minlength=n)
    with np.errstate(invalid="ignore", divide="ignore"):
        E = np.bincount(k, y, n) / np.bincount(k, f, n) - 1
    return [{"b": b, "turbine": G["h"].T[i], "まとまり": j, "n": int(cnt[j]), "E": E[j] if cnt[j] >= LEAST else np.nan} for j in range(n)]


def years(n):
    """まとまりの真ん中の、窓の始まりからの年"""
    return (np.arange(n) + .5) * BLOCK / 365.25


def least(E, w, cuts):
    """重みつきの最小二乗：一定・傾き（年あたり）・季節・段差。返り値：係数と残りのばらつき"""
    t = years(len(E))
    X = np.column_stack([np.ones_like(t), t, np.sin(2 * np.pi * t), np.cos(2 * np.pi * t), *[(np.arange(len(E)) >= c).astype(float) for c in cuts]])
    ok = np.isfinite(E)
    r = np.sqrt(w[ok])
    c = np.linalg.lstsq(X[ok] * r[:, None], E[ok] * r, rcond=None)[0]
    return c, float((w[ok] * (E[ok] - X[ok] @ c) ** 2).sum())


def slope(E, w, remove=True):
    """傾きと、採った段差 [(まとまりの番号, 大きさ)]"""
    E, w, cuts = np.asarray(E, float), np.asarray(w, float), []
    c, sse = least(E, w, cuts)
    while remove and len(cuts) < MOST:
        near = lambda k: any(abs(k - q) < EDGE for q in cuts)
        tries = [(least(E, w, cuts + [k]), k) for k in range(EDGE, len(E) - EDGE + 1) if not near(k)]
        (c2, s2), k = min(tries, key=lambda q: q[0][1])
        if abs(c2[-1]) < BIG or s2 > (1 - CUT) * sse:
            break
        cuts, c, sse = cuts + [k], c2, s2
    return float(c[1]), [(int(k), float(v)) for k, v in zip(cuts, c[4:])]


def add(E, r):
    """窓の始まりから年 r の一定の速さの低下（発電所の全部の風車に同じ）"""
    return (1 + E) * (1 - r * years(len(E))) - 1


def farm(d, r, remove):
    """窓ごとの、風車の傾きの中央値・風車の数・段差の一覧"""
    out, steps = {}, []
    for b, g in d.groupby("b"):
        s = []
        for t, x in g.groupby("turbine"):
            x = x.sort_values("まとまり")
            E = x["E"].to_numpy()
            if np.isfinite(E).mean() < HAVE:
                continue
            v, q = slope(add(E, r), x["n"].to_numpy(), remove)
            s.append(v)
            steps += [{"窓": b, "風車": t, "日": str(np.datetime64(b, "M").astype("datetime64[D]") + BLOCK * k), "段差%": P(z)} for k, z in q]
        out[b] = (float(np.median(s)), len(s))
    return out, steps


rms = lambda v: float(np.sqrt(np.mean(np.square(v))))


def judge(files):
    R, ok = {}, {}
    for site, f in zip(SITES, files):
        d, T = pd.read_csv(f), {}
        for name, remove in (("除かない", False), ("段差を除く", True)):
            base, steps = farm(d, 0.0, remove)
            z = np.array([v[0] for v in base.values()])
            S, q = rms(z), {}
            for r in RATES[1:]:
                g = np.array([v[0] for v in farm(d, r, remove)[0].values()])
                q[f"{r * 100:g}"] = {"警報": int((g < -1.645 * S).sum()), "件": len(g), "傾きに出た割合%（中央値・最小）": [P(np.median((z - g) / r)), P(((z - g) / r).min())]}
            T[name] = {"窓ごとの傾き%（年あたり・風車の数）": {b: [P(v), n] for b, (v, n) in base.items()}, "S%（年あたり）": P(S), "平均%": P(z.mean()), "低下なしの警報": [int((z < -1.645 * S).sum()), len(z)], "入れた低下": q}
            ok.setdefault(name, {})[site] = {k: bool(v["警報"] >= .8 * v["件"]) for k, v in q.items()}
            if remove:
                m = pd.DataFrame(steps, columns=["窓", "風車", "日", "段差%"])
                T["見つかった段差の数（窓 × 風車のうち）"] = [len(m), int(sum(v[1] for v in base.values()))]
                T["段差の多い月（違う風車の数・段差の中央値%）"] = {k: [int(g["風車"].nunique()), round(float(g["段差%"].median()), 2)] for k, g in sorted(m.groupby(m["日"].str[:7]), key=lambda q: -q[1]["風車"].nunique())[:8]}
                T["段差の一覧"] = steps
        R[site] = T
    R["判定"] = {"1. 段差を除くと S が小さくなる": {s: bool(R[s]["段差を除く"]["S%（年あたり）"] < R[s]["除かない"]["S%（年あたり）"]) for s in SITES}, "3. 8 割以上が警報になる": ok,
               "3. 3 か所とも 8 割以上": {n: {f"{r * 100:g}": bool(all(ok[n][s][f"{r * 100:g}"] for s in SITES)) for r in RATES[1:]} for n in ok}}
    return R


def main():
    what, *a = sys.argv[1:]
    out = a[3] if what == "計算" else a[0]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    if what == "計算" and len(a) == 4:
        wf, site, folder, _ = a
        end = f"{int(str(np.datetime64(A.SPAN[site][1], 'M') - 1)[:4]) + 1}-01"
        J = [(i, b) for b in windows(site) for i in range(len(A.M69.SITES[site]["T"]))]
        print(site, len(J), "個の並び・配列は", end, "の前まで", flush=True)
        with get_context("spawn").Pool(6, init, (wf, site, folder, end)) as pool:
            d = pd.DataFrame([r for x in pool.imap(blocks, J, chunksize=2) for r in x])
        d.to_csv(out, index=False)
        print(out, len(d), "行")
    elif what == "判定" and len(a) == 4:
        R = judge(a[1:])
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(R, fh, ensure_ascii=False, indent=1)
        print(json.dumps({k: ({n: v for n, v in t.items() if n != "段差の一覧"} if k != "判定" else t) for k, t in R.items()}, ensure_ascii=False, indent=1))
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
