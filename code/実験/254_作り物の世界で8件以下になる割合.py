"""段階 80 の指紋の前に足した確かめ（250 で、公開した升目 3%・365 日が、率 1 の世界で 95% を覆わなかった後に書いた）。
問い：陸上 3 か所で実際に鳴った警報は 8 件。本当の率がある値の時に、作り物の世界で警報が 8 件以下になる割合はいくつか。5% より小さくなる率から上は、「8 件しか鳴らなかった」ことと合わない＝上限を、式を使わずに世界から直接読む形。
世界は 250 の world のまま。使い方：.venv/bin/python -I 実験/254_作り物の世界で8件以下になる割合.py <結果/生 のフォルダ> <出力の JSON（まだ無いもの）> [1 通りの回数]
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
BELLS, GRID, SEED = 8, (.1, .15, .2, .25, .3, .4, .5, .7, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0), 8200


def few(job):
    L, d, r, kind, times, lims, n = job
    rg, geo = np.random.default_rng([SEED, n]), {s: W.frame(s) for s in lims}
    for v in geo.values():                                                  # くじの日は要らない（警報の数だけを見る）
        v[3].clear()
    k = [W.world(rg, geo, lims, L, d, {s: (np.full(len(v), r) if kind == "同じ" else rg.exponential(r, len(v))) for s, v in lims.items()})[0] for _ in range(times)]
    return {"長さ": L, "低下": d, "率": r, "率の形": kind, "8 件以下の割合": float(np.mean(np.array(k) <= BELLS)), "警報の真ん中": float(np.median(k))}


def main():
    raw, out, *n = sys.argv[1:]
    if os.path.exists(out):
        sys.exit("止める：出力が既にある")
    times = int(n[0]) if n else 1000
    lims = {s: W.A.limits(s, raw)[0].sort_index().to_numpy(float) for s in W.Z.LAND}
    cases = [(L, d, r, kind) for L in W.F.LENGTHS for d in W.F.SIZES for r in GRID for kind in W.KINDS]
    with get_context("spawn").Pool(6) as p:
        R = p.map(few, [(*c, times, lims, j) for j, c in enumerate(cases)], chunksize=4)
    json.dump({"警報": BELLS, "回": times, "種": SEED, "場合": R}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for L in W.F.LENGTHS:
        for d in W.F.SIZES:
            v = {r: max(q["8 件以下の割合"] for q in R if (q["長さ"], q["低下"], q["率"]) == (L, d, r)) for r in GRID}
            print(W.name(L, d), {f"{r:g}": round(100 * q, 1) for r, q in v.items()})


if __name__ == "__main__":
    main()
