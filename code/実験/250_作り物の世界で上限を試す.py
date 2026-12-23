"""段階 80：上限の定義を、答えの分かっている作り物の世界で試す（取り決めの 5 節）。本物のデータは、閾値の大きさ（段階 74 の表）だけを使う。
世界＝陸上 3 か所と同じ形（風車の数・窓・見張る期間・くじの日の決まり）。窓のずれ＝揺れ − 0.85 δ × (6 か月のうち低下の割合) ＋ 0.85 δ × (学ぶ 12 か月のうち低下の割合)。
揺れ＝正規・3 か月ずれた窓と半分重なる相関・大きさは閾値 ÷ 2.33。本当の低下は、見張る期間に一定の率で始まり、長さ L 日で戻る。重なった日は 1 回分だけ下がる。足す低下は、その上に重ねる。
その世界の記録から、本物と同じ手順で、警報を数え、くじの日に低下を足して拾えた割合を出し、上限（220 の bound）を出す。本当の率（その回に測った有効年数で重みを付けた平均）以上なら「覆った」。比は掛けない。
使い方：.venv/bin/python -I 実験/250_作り物の世界で上限を試す.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <出力の JSON（まだ無いもの）> [1 通りの回数]
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


F = load("m249", os.path.join(HERE, "249_長さと大きさの面.py"))
A, C, Z = F.A, F.C, F.Z
LOW, Z99, TIMES, SEED = .85, 2.33, 1000, 8000
RATES, KINDS, PASS, EDGE, ENOUGH, APART = (.05, .1, .25, .5, 1.0), ("同じ", "指数分布"), .93, .95, .75, .10
name = lambda L, d: f"{d * 100:g}%・{L or '終わりまで'}"


def frame(site):
    """窓の頭・6 か月の終わり・学ぶ初めを、見張る期間の初めからの日数で。くじの月ごとの（初めの日, 日数）と、最後の窓の終わりも"""
    w, o = [np.datetime64(x, "M") for x in A.windows(site)], A.day(np.datetime64(A.SITES[site]["watch"][0], "M"))
    n = lambda m: int((A.day(m) - o).astype(int))
    a, z, every = np.datetime64(A.SITES[site]["watch"][0], "M"), w[-1] + A.SPAN, A.SITES[site]["every"]
    months = [(n(a + k), n(min(a + k + every, z)) - n(a + k)) for k in range(0, int((z - a).astype(int)), every)]
    return np.array([n(m) for m in w]), np.array([n(m + A.SPAN) for m in w]), np.array([n(m - A.LEARN) for m in w]), months, n(z)


def cover(a, z, lo, hi):
    """区間 [a, z) が、[lo, hi) を占める割合"""
    return np.clip(np.minimum(z, hi) - np.maximum(a, lo), 0, None) / (hi - lo)


def runs(b):
    """3 か月ずつ続く窓の警報を 1 つにまとめた数（最後の軸が窓）"""
    return b[..., 0].astype(int) + (b[..., 1:] & ~b[..., :-1]).sum(-1)


def world(rg, geo, lims, L, d, lam):
    """作り物の世界 1 つ → (警報の数, 警報の鳴った風車の数, 風車ごとの有効年数, 風車ごとの本当の率, 見張った年数, 鳴った窓の数)"""
    k, bells, S, rate, watched, rang = 0, 0, [], [], 0.0, 0
    for site, (m, e6, l0, months, end) in geo.items():
        lim = lims[site]
        T, X, o = len(lim), len(m), l0[0]
        q = rg.normal(size=(T, X + 1))
        e = (q[:, 1:] + q[:, :-1]) / 2 ** .5 * (lim / Z99)[:, None]
        low = np.zeros((T, end - o))                                        # 本当の低下のある日（学ぶ月の初めから数える）
        for i in range(T):
            for t in rg.integers(0, end, rg.poisson(lam[site][i] * end / 365.25)):
                low[i, t - o:(t + L if L else end) - o] = 1
        c = np.concatenate([np.zeros((T, 1)), np.cumsum(low, 1)], 1)
        part = lambda a, z: (c[:, z - o] - c[:, a - o]) / (z - a)
        e = e - LOW * d * part(m, e6) + LOW * d * part(l0, m)
        was = e < -lim[:, None]
        base = runs(was)
        k, bells, rang = k + int(base.sum()), bells + int(was.any(1).sum()), rang + int(was.sum())
        s = np.zeros(T)
        for a, n in months:
            t = (a + rg.integers(n, size=T))[:, None]
            z = t + L if L else np.full_like(t, 10 ** 9)
            s += (runs(e - LOW * d * cover(t, z, m, e6) + LOW * d * cover(t, z, l0, m) < -lim[:, None]) > base) * n / 365.25
            watched += T * n / 365.25
        S += s.tolist()
        rate += list(lam[site])
    return k, bells, np.array(S), np.array(rate), watched, rang


def case(job):
    """(長さ, 低下, 本当の率, 率の形, 回数, 閾値, 番) → 値の出た数・覆った数など"""
    L, d, r, kind, times, lims, n = job
    rg, geo = np.random.default_rng([SEED, n]), {s: frame(s) for s in lims}
    out = {"長さ": L, "低下": d, "本当の率": r, "率の形": kind, "回": times, "値が出た": 0, "覆った": 0, "分布の平均も覆った": 0, "1 件の上限：値が出た": 0, "1 件の上限：覆った": 0}
    tops, share, rang = [], [], []
    for _ in range(times):
        lam = {s: (np.full(len(v), r) if kind == "同じ" else rg.exponential(r, len(v))) for s, v in lims.items()}
        k, bells, S, rate, watched, w = world(rg, geo, lims, L, d, lam)
        share.append(S.sum() / watched)
        rang.append(w / sum(len(v) * len(geo[s][0]) for s, v in lims.items()))
        if S.sum() <= 0:
            continue
        true = float((S * rate).sum() / S.sum())
        top, one = C.bound(k, S.tolist())["上限（1 基 1 年あたり）"], Z.once(bells, S.tolist())
        if top is not None:
            out["値が出た"] += 1
            out["覆った"] += bool(top >= true)
            out["分布の平均も覆った"] += bool(top >= max(true, r))
            tops.append(top)
        if one is not None:
            out["1 件の上限：値が出た"] += 1
            out["1 件の上限：覆った"] += bool(one >= true)
    return {**out, "上限の真ん中": float(np.median(tops)) if tops else None, "拾えた割合の平均": float(np.mean(share)), "鳴った窓の割合の平均": float(np.mean(rang))}


def label(rows):
    """升目の札。rows＝その升目の、本当の率 × 率の形の全部"""
    if any(v["値が出た"] < ENOUGH * v["回"] for v in rows):
        return {"札": "札を付けられない", "境目": False, "値が出た割合のいちばん低い所": min(v["値が出た"] / v["回"] for v in rows)}
    ok = {r: min(v["覆った"] / v["値が出た"] for v in rows if v["本当の率"] == r) for r in RATES}
    good, low = [r for r in RATES if all(ok[q] >= PASS for q in RATES if q <= r)], min(ok.values())
    return {"札": "上限" if low >= PASS else "参考", "境目": bool(PASS <= low < EDGE), "いちばん低い割合": low, "率がここまでなら覆う": max(good) if good else None, "率ごと": {f"{r:g}": v for r, v in ok.items()}}


def alike(R, J):
    """世界が実際に近いか：段階 74 で出ている 6 つの升目の、陸上の拾えた割合［世界（本当の率 0.05・同じ）・段階 74・差］"""
    out = {}
    for L, form in ((365, "365 日で戻る低下"), (F.END, "記録の終わりまで続く低下")):
        for d in (.02, .03, .05):
            v = J["急な低下"][f"{d * 100:g}%"][form]
            years = {s: v["上限"][s]["見張れた年数"] / v["拾える割合"][s] for s in Z.LAND}
            real = sum(v["上限"][s]["見張れた年数"] for s in Z.LAND) / sum(years.values())
            mine = next(q["拾えた割合の平均"] for q in R if (q["長さ"], q["低下"], q["本当の率"], q["率の形"]) == (L, d, RATES[0], KINDS[0]))
            out[name(L, d)] = [mine, real, mine - real]
    return out


def main():
    raw, top, out, *n = sys.argv[1:]
    if os.path.exists(out):
        sys.exit("止める：出力が既にある")
    times = int(n[0]) if n else TIMES
    lims = {s: A.limits(s, raw)[0].sort_index().to_numpy(float) for s in Z.LAND}
    cases = [(L, d, r, kind) for L in F.LENGTHS for d in F.SIZES for r in RATES for kind in KINDS]
    with get_context("spawn").Pool(6) as p:
        R = p.map(case, [(*c, times, lims, j) for j, c in enumerate(cases)], chunksize=1)
    tags = {name(L, d): label([v for v in R if (v["長さ"], v["低下"]) == (L, d)]) for L in F.LENGTHS for d in F.SIZES}
    near = alike(R, json.load(open(os.path.join(top, "直し.json"), encoding="utf-8")))
    json.dump({"決まり": {"合格": PASS, "境目": EDGE, "値の出た回の下の端": ENOUGH, "回": times, "種": SEED}, "札": tags, "世界が実際に近いか［世界・段階 74・差］": near, "10 ポイントより離れた升目": [t for t, v in near.items() if abs(v[2]) > APART], "場合": R}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for t, v in tags.items():
        print(t, v)
    for t, v in near.items():
        print("近さ", t, [round(100 * q, 1) for q in v])


if __name__ == "__main__":
    main()
