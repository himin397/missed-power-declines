"""段階 19・20 の直し（Codex 段階 17〜21・1 回目の 1・4・5）。結果を見た後の確かめで、新しい判定ではない。
①「2.49 × S」の低下を、実際に入れた時の警報の数：閾値＝−1.645 × S（平均 0・正規分布なら誤報 5%・検知 80% になるはずの組）。S は同じ組から作る（後から見た形）
② 実例で、基準を変えても風車の顔ぶれを変えない（全部の基準で値のある風車だけ）
使い方：.venv/bin/python -I 実験/93_段階19と20の直し.py <気象のフォルダ> <Hill の配列のフォルダ> <段階 19 の出力> <段階 20 の出力> <出力の JSON（まだ無いもの）>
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


C = load("m90", "90_基準を何年分もまとめる.py")
A, B, P = C.A, C.B, C.P
SHORT = {"HillOfTowie": "Hill", "Penmanshiel": "Pen", "Kelmarsh": "Kel"}


def init(*a):
    A.init(*a)


def one(job):
    return A.one(job)


def alarms(E, drops=(.01, .02, .03)):
    """同じ組の E から S を作り、閾値 −1.645 × S で、低下を入れた時の警報の数を数える（低下 k は E を (1+E)(1−k)−1 にする）"""
    E = np.asarray(E, float)
    S = float(np.sqrt((E ** 2).mean()))
    hit = lambda k: int((((1 + E) * (1 - k) - 1) < -1.645 * S).sum())
    return {"件": len(E), "S%": P(S), "平均%": P(E.mean()), "SD%": P(E.std(ddof=1)) if len(E) > 1 else None, "参考尺度（2.49 × S）%": P(B.TIMES * S), "警報の数：低下なし": hit(0), **{f"警報の数：{k * 100:g}%": hit(k) for k in drops}, "警報の数：参考尺度の低下": hit(B.TIMES * S)}


def common(d):
    """全部の基準で値のある風車だけを残して、基準ごとの E%・風車の数。外した風車の名前も返す"""
    d = d[d["見込み"].notna()]
    n = d.groupby("turbine")["b"].nunique()
    keep = sorted(n[n == d["b"].nunique()].index)
    g = d[d["turbine"].isin(keep)].groupby("b")[["実際", "見込み"]].sum()
    h = d.groupby("b")[["実際", "見込み"]].sum()
    return {"残した風車": len(keep), "外した風車": sorted(set(d["turbine"]) - set(keep)), "E%": {b: P(v) for b, v in (g["実際"] / g["見込み"] - 1).items()},
            "そろえる前の E%（風車の数）": {b: [P(v), int((d["b"] == b).sum())] for b, v in (h["実際"] / h["見込み"] - 1).items()}}


def main():
    wf, arr, r19, r20, out = sys.argv[1:6]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    R = {"① 参考尺度の低下を、実際に入れた時": {}}
    for site in C.SITES:
        f = B.farm(pd.read_csv(os.path.join(r19, SHORT[site] + "_年.csv")))
        f = f[f["物差し"] == B.MAIN]
        t = {f"基準 1 年・g={g}": alarms(f[f["名前"] == f"g{g}"]["E"]) for g in (1, 2, 3)}
        q = B.farm(C.same_turbines(pd.read_csv(os.path.join(r20, SHORT[site] + ".csv"))))
        for k in C.LONG:
            t[f"段階 20・基準 {k} 年"] = alarms(q[(q["物差し"] == B.MAIN) & (q["名前"] == f"基準{k}年")]["E"])
        R["① 参考尺度の低下を、実際に入れた時"][site] = t
    J = [(B.MAIN, i, f"{y}-07", 12, [("前の年を変える", "2023-06", 9)]) for y in range(2016, 2022) for i in range(21) if i != 12]
    with get_context("spawn").Pool(6, init, (wf, "HillOfTowie", arr, "2025-01")) as pool:
        d = pd.DataFrame([r for x in pool.imap(one, J, chunksize=4) for r in x])
    R["② 段階 19 の実例（前の 12 か月を変える）"] = common(d)
    d = pd.read_csv(os.path.join(r20, "Hill.csv"))
    R["② 段階 20 の実例（基準の長さを変える）"] = common(d[(d["物差し"] == B.MAIN) & d["名前"].str.startswith("実例")])
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
