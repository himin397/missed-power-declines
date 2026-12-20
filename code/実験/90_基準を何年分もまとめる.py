"""段階 20：気象データの物差しで、基準を 1・2・3 年と長くした時の、発電所全体のずれ E の揺れを、同じ後の期間どうしで比べる。計算の部品は `87`、まとめ方は `88` のまま。
使い方（.venv/bin/python -I 実験/90_基準を何年分もまとめる.py に続けて）：
  計算 <気象のフォルダ> <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）>
  判定 <出力の JSON（まだ無いもの）> <Hill の CSV> <Pen の CSV> <Kel の CSV> <段階 19 の出力のフォルダ>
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


A, B = load("m87", "87_気象を物差しにした計算.py"), load("m88", "88_気象を物差しにした判定.py")
SITES, P = ("HillOfTowie", "Penmanshiel", "Kelmarsh"), B.P
LONG, IDEAL = (1, 2, 3), float(np.sqrt((1 + 1 / 3) / 2))


def plan(site):
    """（物差し, 風車, 基準の始まり, 基準の長さ, [(名前, 後の始まり, 後の長さ)]）。名前の先頭の数＝基準の年数"""
    a, z = (np.datetime64(v, "M") for v in A.SPAN[site])
    n, out, t = len(A.M69.SITES[site]["T"]), [], a + 36
    while t + 12 <= z:
        out += [(r, i, str(t - 12 * k), 12 * k, [(f"基準{k}年", str(t), 12)]) for k in LONG for r in A.RULERS for i in range(n)]
        t += 3
    if site in A.REAL:                                                # 後付けの直前（2022-06）までの 1〜6 年 → 2023-06 から 9 か月
        b, skip = np.datetime64(A.REAL[site][0], "M") + 12, A.REAL[site][1]
        out += [(r, i, str(b - 12 * k), 12 * k, [(f"実例{k}年", str(b + 11), 9)]) for k in range(1, 7) for r in A.RULERS for i, w in enumerate(A.M69.SITES[site]["T"]) if w != skip]
    return out


def init(*a):
    A.init(*a)


def one(job):
    return A.one(job)


def calc(wf, site, folder, out):
    end = "2025-01" if site in A.REAL else f"{int(str(np.datetime64(A.SPAN[site][1], 'M') - 1)[:4]) + 1}-01"
    J = plan(site)
    print(site, len(J), "回の当てはめ", flush=True)
    with get_context("spawn").Pool(6, init, (wf, site, folder, end)) as pool:
        d = pd.DataFrame([r for x in pool.imap(one, J, chunksize=4) for r in x])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["見込み"].isna().sum()))


def same_turbines(d):
    """後の期間ごとに、基準 1・2・3 年の全部で値のある風車だけを残す（風車の顔ぶれの違いで差が出ないように）"""
    d = d[d["名前"].str.startswith("基準")]
    ok = d[d["見込み"].notna()].groupby(["物差し", "a", "turbine"])["名前"].nunique() == len(LONG)
    return d[ok.reindex(pd.MultiIndex.from_frame(d[["物差し", "a", "turbine"]]), fill_value=False).to_numpy()]


def judge(files, old):
    R, S = {}, {}
    for site, p in zip(SITES, files):
        d = pd.read_csv(p)
        f = B.farm(same_turbines(d))
        R[site] = {r: {f"基準{k}年": {"件": len(g), "S%": P(np.sqrt((g["E"] ** 2).mean())), "平均%": P(g["E"].mean()), "最小%": P(g["E"].min()), "最大%": P(g["E"].max()), "参考尺度%（2.49 × S）": P(B.TIMES * np.sqrt((g["E"] ** 2).mean()))}
                       for k in LONG for g in [f[(f["物差し"] == r) & (f["名前"] == f"基準{k}年")]]} for r in A.RULERS}
        S[site] = {k: float(np.sqrt((f[(f["物差し"] == B.MAIN) & (f["名前"] == f"基準{k}年")]["E"] ** 2).mean())) for k in LONG}
        # 基準 1 年の値が、段階 19 の g＝1 の値と同じか（顔ぶれをそろえる前の表どうしで）
        x = B.farm(pd.read_csv(os.path.join(old, {"HillOfTowie": "Hill", "Penmanshiel": "Pen", "Kelmarsh": "Kel"}[site] + "_年.csv")))
        x = x[x["名前"] == "g1"].set_index(["物差し", "a"])["E"]
        y = B.farm(d[d["名前"] == "基準1年"]).set_index(["物差し", "a"])["E"]
        R[site]["段階 19 の同じ組との差の最大%"] = P((x.reindex(y.index) - y).abs().max())
        if d["名前"].str.startswith("実例").any():
            e = B.farm(d[d["名前"].str.startswith("実例")])
            R["実例（後付けの後の E%・基準の年数ごと）"] = {r: {t["名前"][2:]: [P(t["E"]), int(t["風車"])] for _, t in g.iterrows()} for r, g in e.groupby("物差し", sort=False)}
    pool = {k: float(np.sqrt(np.mean([S[s][k] ** 2 for s in SITES]))) for k in LONG}
    R["判定"] = {"1. 基準 3 年の S が 1 年より小さい": {s: bool(S[s][3] < S[s][1]) for s in SITES}, "2. 3 か所まとめた S%": {k: P(v) for k, v in pool.items()}, "2. 3 年 ÷ 1 年": round(pool[3] / pool[1], 2), "独立ならこうなる比": round(IDEAL, 2),
               "3. 基準 3 年の参考尺度%（2.49 × S）": {s: P(B.TIMES * S[s][3]) for s in SITES}, "3. 3 か所とも 3% より小さい": bool(all(B.TIMES * S[s][3] < B.GOAL for s in SITES))}
    return R


def main():
    what, *a = sys.argv[1:]
    out = a[3] if what == "計算" else a[0]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    if what == "計算" and len(a) == 4:
        calc(*a)
    elif what == "判定" and len(a) == 5:
        R = judge(a[1:4], a[4])
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(R, fh, ensure_ascii=False, indent=1)
        print(json.dumps(R, ensure_ascii=False, indent=1))
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
