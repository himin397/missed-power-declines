"""段階 76【探索】の追加（2026-12-22 22 時台・`232` の計算の途中・結果を見る前）：停止や抑制の記録が無い時の、行の外し方で、`232` と同じ組を流す。
理由＝新しい 4 か所（中国・デンマーク・ブラジル 2 か所）には、停止や抑制の記録が無い（`233` の下見）。手元の 4 か所の `ok` は記録を使っているので、そのままでは比べる条件が違う。
外し方（出力と、自分の風速計だけ）：学ぶ期間の、その風車の出力が 0 より大きい行で、風速 1 m/s ごとの出力の中央値を出す（30 行に満たないますは使わない＝外さない）。出力が 0 以下か、その中央値の HALF 倍に満たない行を外す。比べる期間にも、同じ中央値を当てる。翼の改修の期間も外さない（知らないとみなす）
使い方：.venv/bin/python -I 実験/234_記録なしで外す.py <結果/生 のフォルダ> <出力の CSV（まだ無いもの）> [間引きの割合：デンマークのように、残す行の割合。まとまりは 5 日]
  その後の「選ぶ」は `232` をそのまま使う"""
import importlib.util
import os
import sys
import tempfile
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m232", os.path.join(HERE, "232_短い手順の候補.py"))
E = importlib.util.module_from_spec(s)
s.loader.exec_module(E)
A, HALF, FEW = E.A, .5, 30
G = {}


def raw_arrays(site, raw):
    """(出力, 風速, 向き)。`218` と同じ配列・同じ期間。停止などの印は使わない"""
    c = A.SITES[site]
    if c["key"] is None:
        F, (a, z) = np.datetime64("2008-01-01"), (np.datetime64(c["first"]), A.day(c["watch"][1]))
        cut = slice(int((a - F).astype(int)) * A.DAY, int((z - F).astype(int)) * A.DAY)
        return tuple(np.array(np.load(os.path.join(raw, c["folder"], k + ".npy"), mmap_mode="r")[cut], float) for k in ("power", "wind", "yaw"))
    y = [np.load(os.path.join(raw, c["folder"], f"{v}.npz")) for v in range(int(c["first"][:4]), int(str(np.datetime64(c["watch"][1], "M") - 1)[:4]) + 1)]
    return tuple(np.concatenate([a[k] for a in y]).astype(float) for k in ("power", "wind", "yaw"))


def usable(p, v, learn, both):
    """both の行（学ぶ＋比べる）の、使える行の印。中央値は learn の行だけから作る"""
    out = np.zeros((len(both), p.shape[1]), bool)
    for j in range(p.shape[1]):
        a, b = p[learn, j], v[learn, j]
        good = np.isfinite(a) & np.isfinite(b) & (a > 0)
        bins = np.clip(b[good], 0, 39).astype(int)
        m = np.full(40, -np.inf)
        for k in np.unique(bins):
            if (bins == k).sum() >= FEW:
                m[k] = np.median(a[good][bins == k])
        x, w = p[both, j], v[both, j]
        ok = np.isfinite(x) & np.isfinite(w) & (x > 0)
        out[ok, j] = x[ok] >= HALF * m[np.clip(w[ok], 0, 39).astype(int)]
    return out


def init(folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    G["folder"] = folder


def job(z):
    site, start, L, S, i = z
    if G.get("site") != site:
        G.update({k: np.load(os.path.join(G["folder"], site, k + ".npy"), mmap_mode="r") for k in ("power", "wind", "yaw")}, site=site, key=None)
    if G["key"] != (start, L, S):
        first = np.datetime64(A.SITES[site]["first"])
        r = lambda m: int((A.day(np.datetime64(start, "M") + m) - first).astype(int)) * A.DAY
        both = np.arange(r(0), r(L + S))
        ok = usable(G["power"], G["wind"], np.arange(r(0), r(L)), both)
        if G["keep"] < 1:                                                 # 5 日のまとまりごとに、発電所の全部の行を落とす
            days = (both - both[0]) // (5 * A.DAY)
            ok &= (np.random.default_rng([76, int(both[0])]).random(days.max() + 1) < G["keep"])[days][:, None]
        G.update(key=(start, L, S), P=np.asarray(G["power"][both]), ok=ok, d=A.M.farm_direction(np.asarray(G["yaw"][both]), ok), cut=r(L) - r(0))
    n = len(G["ok"])
    e, m = E.deviation(G["P"], G["ok"], G["d"], A.SITES[site]["rated"], i, np.arange(G["cut"]), np.arange(G["cut"], n))
    return {"発電所": site, "始まり": start, "学ぶ": L, "比べる": S, "風車": i, "行": m, **{f"e{round(100 * q)}": v for q, v in e.items()}}


def start_worker(folder, keep):
    init(folder)
    G["keep"] = keep


def main(raw, out, keep="1"):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    with tempfile.TemporaryDirectory() as tmp:
        for site in A.SITES:
            os.makedirs(os.path.join(tmp, site))
            for k, v in zip(("power", "wind", "yaw"), raw_arrays(site, raw)):
                np.save(os.path.join(tmp, site, k + ".npy"), v)
        jobs = [(s, x, L, S, i) for s in A.SITES for L, S in E.PLANS for x in E.starts(s, L + S) for i in range(len(A.SITES[s]["T"]))]
        print("仕事", len(jobs), flush=True)
        with get_context("spawn").Pool(6, start_worker, (tmp, float(keep))) as pool:
            R = []
            for k, r in enumerate(pool.imap_unordered(job, jobs, chunksize=6), 1):
                R.append(r)
                if k % 1000 == 0:
                    print(k, flush=True)
    pd.DataFrame(R).sort_values(["発電所", "学ぶ", "始まり", "風車"]).to_csv(out, index=False)
    print("書いた", len(R))


if __name__ == "__main__":
    main(*sys.argv[1:])
