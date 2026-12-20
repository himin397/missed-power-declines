"""段階 18-1：基準の 1 年（始まり b から 12 か月）と、その g 年後の 1 年を比べた時のずれ e を計算する。判定は `84`。
推定の方法は段階 14〜17 のまま（`69` の部品）。年 r の速さで進む低下は、比べる期間に r × g の一定の低下として入れる。
使い方（.venv/bin/python -I 実験/83_離れた年どうしの計算.py に続けて）：
  <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）> [一緒]
  一緒＝一番早い基準の年だけ。比べる期間の全部の風車に、年 1% × g の低下（定格の手前だけに効く形）を入れた時と入れない時の e を並べる
"""
import importlib.util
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


M69 = load("m75", "75_続けて外れた時の計算.py").M69                 # Kelmarsh の値も入っている
SPAN = {"HillOfTowie": ("2016-01", "2021-09"), "Penmanshiel": ("2018-07", "2024-01"), "Kelmarsh": ("2018-01", "2025-01")}      # 使える期間（終わりの月は含まない）
RATES = (0.0, 0.002, 0.005, 0.010, 0.016)                            # 1 年あたりの低下
YEAR, STEP, TOGETHER = 12, 3, 0.010


def plan(site):
    """（g, b, r ごとに入れる低下つきの仕事）の並び"""
    a, z = (np.datetime64(v, "M") for v in SPAN[site])
    out, g = [], 1
    while a + YEAR * (g + 1) <= z:
        b = a
        while b + YEAR * (g + 1) <= z:
            out += [(g, b, (i, b + YEAR * g, YEAR, b, YEAR, tuple(-r * g for r in RATES))) for i in range(len(M69.SITES[site]["T"]))]
            b += STEP
        g += 1
    return out


def init(*a):
    M69.init(*a)


def one(job):
    g, b, inner = job
    return [{"g": g, "b": str(b), "r": r, **x} for r, x in zip(RATES, M69.solo(inner))]


def together(job):
    """全部の風車が一緒に下がる時。入れる低下は、風車ごとに、比べる期間の使う行の発電量の r × g（単独で入れる時と同じ決め方）"""
    g, b, (i, cut, W, base, bW, _) = job
    G = M69.G
    h, D = G["h"], G["D"]
    E, B = h.months(cut, W)[0], h.months(base, bW)[0]
    p = D["power"].copy()
    for j in range(len(h.T)):
        v, use = D["power"][E, j].astype(float), D["ok"][E, j]
        x = v[use]
        if len(x):
            p[E, j] = h.change(v, -TOGETHER * g, (float((h.shape(x) * x).sum()), float(x.sum())))
    refs = [j for j in range(len(h.T)) if j != i]
    e = [h.estimate({**D, "power": q}, G["dir"], i, refs, E, B, M69.METHOD, M69.BAND)["e"] for q in (D["power"], p)]
    return [{"g": g, "b": str(b), "turbine": h.T[i], "e": e[0], "e_一緒": e[1], "見える割合": (e[0] - e[1]) / ((1 + e[0]) * TOGETHER * g)}]


def until(site):
    """読む配列の終わり：使える期間の最後の年の終わりまで"""
    return f"{int(str(np.datetime64(SPAN[site][1], 'M') - 1)[:4]) + 1}-01"


def main():
    if len(sys.argv) not in (4, 5) or sys.argv[1] not in SPAN or sys.argv[4:] not in ([], ["一緒"]):
        sys.exit("止める：使い方が違う")
    site, folder, out = sys.argv[1:4]
    f = together if sys.argv[4:] else one
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    J = [j for j in plan(site) if f is one or str(j[1]) == SPAN[site][0]]
    print(site, len(J), "回の当てはめ・g ごと", {g: sum(j[0] == g for j in J) for g in sorted({j[0] for j in J})}, "・配列は", until(site), "の前まで", flush=True)
    with get_context("spawn").Pool(6, init, (site, folder, until(site))) as pool:
        d = pd.DataFrame([r for x in pool.imap(f, J, chunksize=4) for r in x])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["e"].isna().sum()))


if __name__ == "__main__":
    main()
