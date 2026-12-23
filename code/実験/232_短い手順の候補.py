"""段階 76【探索】：1 年分の記録だけで動く、急な低下の見張りの手順を選ぶ（手元の 4 か所）。
取り決め＝`結果/段階76_短い記録用の手順を選ぶ_探索の取り決め_2026-12-22.md`。配列の読み方は `実験/218`（段階 74）、見込みは `道具箱/mihari.py` の回帰。
使い方（.venv/bin/python -I 実験/232_短い手順の候補.py に続けて）：
  計算 <結果/生 のフォルダ> <出力の CSV（まだ無いもの）>   … 発電所・区切り・組・風車ごとのずれ（低下なしと、2・3・5% を入れた時）
  選ぶ <計算の CSV> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys
import tempfile
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A = load("m218", os.path.join(HERE, "218_急な低下はいつ始まっても拾えるか.py"))
M = A.M
PLANS, STEP, DROPS, TOP, MIN_ROWS = ((6, 6), (8, 4), (9, 3), (12, 6)), 3, (.02, .03, .05), .97, 400
RATES, RULES = (.01, .02), ("ばらつき", "一律", "両方")
G = {}


def deviation(p, ok, d, rated, i, learn, test):
    """風車 i の {低下: ずれ} と使った行の数。learn・test＝行の番号。行が足りなければ NaN"""
    J = [j for j in range(p.shape[1]) if j != i]

    def use(k):
        x = np.where(ok[np.ix_(k, J)], p[np.ix_(k, J)], np.nan)
        good = ok[k, i] & (np.isfinite(x).sum(1) >= max(1, (len(J) + 1) // 2)) & np.isfinite(d[k])
        x, r = x[good], np.deg2rad(d[k[good]])
        return (np.column_stack([x, np.sin(r), np.cos(r), np.nanmedian(x, 1)]) if good.any() else np.empty((0, len(J) + 3))), p[k[good], i].astype(float)
    (x, y), (u, v) = use(learn), use(test)
    if min(len(y), len(v)) < MIN_ROWS:
        return {q: np.nan for q in (0, *DROPS)}, len(v)
    has = np.isfinite(x).any(0)
    f = M.fit(x[:, has], y).predict(u[:, has]).sum()
    if not f > 0:
        return {q: np.nan for q in (0, *DROPS)}, len(v)
    return {q: float(np.where(v < TOP * rated, v * (1 - q), v).sum() / f - 1) for q in (0, *DROPS)}, len(v)


def init(folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    G["folder"] = folder


def job(z):
    site, start, L, S, i = z
    if G.get("site") != site:
        G.update({k: np.load(os.path.join(G["folder"], site, k + ".npy"), mmap_mode="r") for k in ("power", "ok", "dir")}, site=site)
    first = np.datetime64(A.SITES[site]["first"])
    r = lambda m: int((A.day(np.datetime64(start, "M") + m) - first).astype(int)) * A.DAY
    e, n = deviation(G["power"], G["ok"], G["dir"], A.SITES[site]["rated"], i, np.arange(r(0), r(L)), np.arange(r(L), r(L + S)))
    return {"発電所": site, "始まり": start, "学ぶ": L, "比べる": S, "風車": i, "行": n, **{f"e{round(100 * q)}": v for q, v in e.items()}}


def starts(site, months):
    """区切りの頭（3 か月ごと）。配列の最初の月から、最後の月を越えない所まで"""
    s = A.SITES[site]
    a, z = np.datetime64(s["first"], "M"), np.datetime64(s["watch"][1], "M")
    return [str(a + k) for k in range(0, int((z - a).astype(int)) - months + 1, STEP)]


def compute(raw, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    with tempfile.TemporaryDirectory() as tmp:
        for site in A.SITES:
            A.write(tmp, site, *A.arrays(site, raw))
        jobs = [(s, x, L, S, i) for s in A.SITES for L, S in PLANS for x in starts(s, L + S) for i in range(len(A.SITES[s]["T"]))]
        print("仕事", len(jobs), flush=True)
        with get_context("spawn").Pool(6, init, (tmp,)) as pool:
            R = []
            for k, r in enumerate(pool.imap_unordered(job, jobs, chunksize=4), 1):
                R.append(r)
                if k % 1000 == 0:
                    print(k, flush=True)
    pd.DataFrame(R).sort_values(["発電所", "学ぶ", "始まり", "風車"]).to_csv(out, index=False)
    print("書いた", len(R))


def center(q):
    """窓ごとの、中央値 m とばらつき s（低下なしのずれから。値のある風車が 4 基に満たない窓は使わない）"""
    g = q.groupby(["発電所", "学ぶ", "始まり"])["e0"]
    m, n = g.transform("median"), g.transform("count")
    s = 1.4826 * (q["e0"] - m).abs().groupby([q["発電所"], q["学ぶ"], q["始まり"]]).transform("median")
    return q.assign(m=m, s=s)[(n >= 4) & q["e0"].notna()]


def score(q, col, rule, ratio):
    """小さいほど警報に近い値。線は −1 倍で 1 つの数にする。ratio＝「両方」の時の c ÷ k（% を s で割った物の比）"""
    z, c = -(q[col] - q["m"]) / q["s"], -(q[col] - q["m"])
    return z if rule == "ばらつき" else c if rule == "一律" else np.minimum(z, c / ratio)


def line(q, v, rate):
    """4 か所を同じ重みで平均した警報の割合が rate になる線（重みつきの上側の点）"""
    w = (1 / q.groupby("発電所")["e0"].transform("count")).to_numpy()
    o = np.argsort(-v.to_numpy())
    k = np.searchsorted(np.cumsum(w[o]) / w.sum(), rate)
    return float(v.to_numpy()[o][min(k, len(o) - 1)])


def shares(q, v, t):
    return {s: float((g > t).mean()) for s, g in v.groupby(q["発電所"])}


def choose(path, out):
    q0 = pd.read_csv(path)
    ratio = .01                                                          # 「両方」：1 s と 1% を同じ重さに置く
    R = []
    for L, S in PLANS:
        q = center(q0[(q0["学ぶ"] == L) & (q0["比べる"] == S)])
        for rule in RULES:
            v = {k: score(q, f"e{k}", rule, ratio) for k in (0, 2, 3, 5)}
            for rate in RATES:
                t = line(q, v[0], rate)
                hit = {k: shares(q, v[k], t) for k in v}
                out1 = {}
                for s in A.SITES:                                         # 1 か所を抜いて線を決め、抜いた所に当てる
                    keep = q["発電所"] != s
                    u = line(q[keep], v[0][keep], rate)
                    out1[s] = {k: float((v[k][~keep] > u).mean()) for k in v}
                R.append({"学ぶ": L, "比べる": S, "線の作り方": rule, "警報の割合": rate, "線": t, "窓×風車": {s: int(n) for s, n in q["発電所"].value_counts().items()}, "始まりの数": q.groupby("発電所")["始まり"].nunique().to_dict(),
                          "見つける割合（4 か所の平均）［2・3・5%］": [float(np.mean(list(hit[k].values()))) for k in (2, 3, 5)], "発電所ごと［警報・2・3・5%］": {s: [hit[k][s] for k in (0, 2, 3, 5)] for s in A.SITES},
                          "その発電所を抜いて決めた線で［警報・2・3・5%］": {s: [out1[s][k] for k in (0, 2, 3, 5)] for s in A.SITES}, "ずれの散らばり（発電所ごとの、m からの離れの SD %）": {s: 100 * float((g["e0"] - g["m"]).std()) for s, g in q.groupby("発電所")}})
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    for r in R:
        print(r["学ぶ"], r["比べる"], r["線の作り方"], r["警報の割合"], f"線 {r['線']:.4f}", [round(x, 3) for x in r["見つける割合（4 か所の平均）［2・3・5%］"]], {s: [round(x, 3) for x in v] for s, v in r["その発電所を抜いて決めた線で［警報・2・3・5%］"].items()})


if __name__ == "__main__":
    {"計算": compute, "選ぶ": choose}[sys.argv[1]](*sys.argv[2:])
