"""段階 69 の計算の前：試験の無い 3 つの年（2021・2022・2025 年の 2〜4 月）の行から、判定の物差しの性質を 2 つ数える。2026-02 以後は使わない。
  見える割合：100 分の組をでたらめに間引いて行の数をそろえ、入の側に変化を入れて、片側 p が 0.05 以下になる割合。変化 0% の列も出す（入と切の順をでたらめに決めているので、作りの上で約 5% になるはずの確かめ）
  何も無い時：入り切りを規則どおりの 50 分の周期のまま、始まりを 10 分ずつ 5 通りにずらした時の、D ÷（入れ替えた時の SD）と片側 p。1 より大きく散らばれば、入れ替えの p は鳴りやすすぎる（5 通りは同じ行を使うので独立ではない）
使い方：.venv/bin/python -I 実験/202_段階69_見分けられる大きさ.py <前の年の CSV のフォルダ> <出力の JSON（まだ無いもの）>（約 4 分）"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import importlib.util
import json
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m200", os.path.join(HERE, "200_入り切りの試験で見えるか.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
ROWS = (400, 650, 1000)                                                   # 入と切を合わせた行の数。1 月は 24.5 日で 196 行（西の 4 基）＝86 日なら約 690 行
CHANGE = {"ずらす側": (0.0, -.02, -.022, -.03, -.035, -.04, -.05, -.06), "助けられる側": (0.0, .03, .05, .07, .10)}      # −2.2・−3.5%＝1 月の命令の大きさから見込む損（8 割だけ動いた時・全部）
TRIES, FLIP, SEED = 1000, 400, 6902


def year(job):
    folder, y = job
    g, R = np.random.default_rng([SEED, int(y)]), {"見える割合": {}, "何も無い時": {}}
    q = pd.read_csv(os.path.join(folder, y + ".csv"), float_precision="round_trip", keep_default_na=False, na_values=[""], dtype={"時": str, **{f"助け_{t}": str for t in Z.T}})
    mid = Z.sectors(Z.lookup())
    pairs = [p for p in mid if q[f"命令_{p[0]}"].abs().max() >= Z.LIMIT]
    X = Z.pick(q, pairs)
    for side, changes in CHANGE.items():
        x, sign = X[side], -1 if side == "ずらす側" else 1
        on, e, f = x["入"].to_numpy() == 1, x["実際"].to_numpy(float), x["見込み"].to_numpy(float)
        u, k = np.unique(x["続き"].to_numpy(int) // 2, return_inverse=True)
        S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (e, f)])
        size = np.bincount(k)
        for rows in ROWS:
            hit, sd = {c: 0 for c in changes}, []
            for _ in range(TRIES):
                order = g.permutation(len(u))
                use = order[:np.searchsorted(np.cumsum(size[order]), rows) + 1]
                P, w0 = S[:, use], g.integers(0, 2, len(use)).astype(bool)                                      # w0＝実際の入と切の順も、でたらめに決める
                a = [np.where(w0, P[2 + j], P[j]) for j in (0, 1)] + [np.where(w0, P[j], P[2 + j]) for j in (0, 1)]
                W = np.vstack([np.zeros(len(use), bool), g.integers(0, 2, (FLIP, len(use))).astype(bool)])
                for c in changes:
                    b = [a[0] * (1 + c), *a[1:]]
                    t = [np.where(W, b[2 + j], b[j]).sum(1) for j in (0, 1)] + [np.where(W, b[j], b[2 + j]).sum(1) for j in (0, 1)]
                    D = t[0] / t[1] / (t[2] / t[3]) - 1
                    hit[c] += (sign * D >= sign * D[0] - 1e-12).mean() <= .05
                sd.append((a[0].sum() / a[1].sum()) / (a[2].sum() / a[3].sum()) - 1)
            R["見える割合"].setdefault(side, {})[f"{rows} 行"] = {"偶然の差の SD %": round(100 * float(np.std(sd)), 2), "片側 p 0.05 以下になる割合": {f"{100 * c:+g}%": hit[c] / TRIES for c in changes}}
    for k in range(5):
        n = q["番号"].to_numpy() + k
        v = q.assign(入=((n // 5) % 2 == 0).astype(float), 続き=n // 5, 直後=(n % 5 == 0).astype(int))
        F = Z.flips(int(v["続き"].max()) // 2 + 1)
        for side, x in Z.pick(v, pairs).items():
            r = Z.test(x, F, {"ずらす側": -1, "助けられる側": 1}.get(side, 0))
            R["何も無い時"].setdefault(side, []).append({"始まりのずらし（10 分の数）": k, "D %": r["D %"], "D ÷ SD": r["D %"] / r["入れ替えた時の SD %"], "p": r["片側 p"]})
    return y, R


def main():
    folder, out = sys.argv[1:3]
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    with get_context("spawn").Pool(3) as p:
        R = dict(p.map(year, [(folder, y) for y in ("2021", "2022", "2025")]))
    json.dump(R, open(out, "x", encoding="utf-8"), ensure_ascii=False, indent=1)
    for side in CHANGE:
        for rows in ROWS:
            print(side, rows, {y: (v["見える割合"][side][f"{rows} 行"]["偶然の差の SD %"], {c: f"{100 * d:.0f}%" for c, d in v["見える割合"][side][f"{rows} 行"]["片側 p 0.05 以下になる割合"].items()}) for y, v in R.items()})
    for side in R["2021"]["何も無い時"]:
        z = [x["D ÷ SD"] for v in R.values() for x in v["何も無い時"][side]]
        print("何も無い時", side, "D ÷ SD の二乗平均の根", round(float(np.sqrt(np.mean(np.square(z)))), 2), "・p 0.05 以下", sum(x["p"] <= .05 for v in R.values() for x in v["何も無い時"][side]), "/", len(z))


if __name__ == "__main__":
    main()
