"""段階 24 の事後の確かめ（結果を見た後・判定には使わない）。
① 境の日の数え直し：10 日ごとの CSV から、標準ライブラリだけで境を探し直す（99 と同じか）・当たりの幅の余りを 0・5・10・15 日に変えた時の数
② 冬をまたいだ 8 基：境は、作業の最後の日から何日か
③ 作業の後に、風速計の読みが上がったか：T13（2021-10 から変わっていない）の読みと風向きから見込んだ読みとの比（決める期間＝作業の前の 10〜6 月・比べる期間＝作業の後の同じ 10〜6 月を 2 回）。作業の無い年の同じ作りも並べる
   **最初の版は、T13 の読みとの単純な比（風向きも季節もそろえない）で +6.5% と出していた（`事後の確かめ.json`）。この比は、作業と関係なく月ごとに 0.78〜0.94 も動くので、使わない**。止まっている時の比も、同じ理由と行の少なさで使えない
④ T13 の読みの上振れ（段階 22 の +7.0%）を、季節をそろえた基準で見直す（Codex 段階 22・23 の推奨 2）
使い方：.venv/bin/python -I 実験/100_段階24_事後の確かめ.py <気象のフォルダ> <Hill の配列のフォルダ> <段階 24 の出力のフォルダ> <出力の JSON（まだ無いもの）>
"""
import csv
import datetime as dt
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M, E = load("m99", "99_改修の時期を当てる.py"), load("m96", "96_段階22_事後の確かめ.py")
P, T13 = M.P, 12


def init(*a):
    """並列の子に渡せるよう、このファイルに置く（中身は 96 のまま）"""
    E.init(*a)


def reading(job):
    return E.reading(job)


def again(path, kind="A"):
    """① 標準ライブラリだけ：風車ごとの境（前の終わり・後の始まり）と段差"""
    rows = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["信号"] == kind and r["窓"] == "改修":
            rows.setdefault(r["turbine"], []).append((dt.date.fromisoformat(r["始まり"]), int(r["n"]), float(r["E"]) if r["E"] else None))
    out, ten = {}, dt.timedelta(days=10)
    for t, v in rows.items():
        v.sort()
        s, e, v = v[0][0], v[0][0] + ten * len(v), [x for x in v if x[2] is not None]
        mean = lambda q: sum(n * x for _, n, x in q) / sum(n for _, n, _ in q)
        top = None
        for k in range(1, len(v)):
            u, w = v[k - 1][0] + ten, v[k][0]
            if (u - s).days < 60 or (e - w).days < 60:
                continue
            a, b = v[:k], v[k:]
            ma, mb = mean(a), mean(b)
            sse = sum(n * (x - ma) ** 2 for _, n, x in a) + sum(n * (x - mb) ** 2 for _, n, x in b)
            if top is None or sse < top[0]:
                top = (sse, u, w, mb - ma)
        out[t] = top[1:]
    return out


def main():
    wf, folder, src, out = sys.argv[1:5]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    h = M.A.M69.M63.M59
    works = {h.H.T[i]: v for i, v in h.works().items()}
    js, R = json.load(open(os.path.join(src, "まとめ.json"), encoding="utf-8")), {}
    got = again(os.path.join(src, "10日ごと.csv"))
    rows = js["A"]["風車ごと"]
    R["① 数え直しが一致（境の日と段差）"] = f"{sum([str(got[t][0]), str(got[t][1])] == rows[t]['境'] and abs(got[t][2] * 100 - rows[t]['段差%']) < .006 for t in rows)}/{len(rows)}"
    day = dt.date.fromisoformat
    R["① 当たりの幅の余りを変えた時の当たり（12 基）"] = {f"{s} 日": sum(got[t][1] >= day(works[t][0]) - dt.timedelta(days=s) and got[t][0] <= day(works[t][1]) + dt.timedelta(days=s) for t in M.SHORT) for s in (0, 5, 10, 15)}
    R["② 冬をまたいだ 8 基：境 − 作業の最後の日（日）・段差%"] = {t: [(got[t][1] - day(works[t][1])).days, round(got[t][2] * 100, 2)] for t in sorted(works) if t not in M.SHORT and t != "T13"}
    R["③ T13 の読みと風向きから見込んだ値に対する、読みの変化%（回っている時・10〜6 月どうし）"] = {}
    with get_context("spawn").Pool(6, init, (wf, folder)) as pool:
        ix = [h.H.T.index(t) for t in M.SHORT]
        for name, b, a in (("作業の前後 2021-10 → 2022-10", "2021-10", "2022-10"), ("作業の前後 2021-10 → 2023-10", "2021-10", "2023-10"), ("作業なし 2016-10 → 2017-10", "2016-10", "2017-10"), ("作業なし 2018-10 → 2019-10", "2018-10", "2019-10"), ("作業なし 2018-10 → 2020-10", "2018-10", "2020-10")):
            g = pool.map(reading, [(i, [T13], b, 9, a, 9) for i in ix])
            x = np.array([v[0][0] for _, v in g])
            x = x[np.isfinite(x)]
            R["③ T13 の読みと風向きから見込んだ値に対する、読みの変化%（回っている時・10〜6 月どうし）"][name] = {"中央値": P(np.median(x)), "最小": P(x.min()), "最大": P(x.max()), "プラスの数": [int((x > 0).sum()), len(x)], "風車ごと": {h.H.T[i]: P(v[0][0]) for i, v in g}}
    R["④ T13 の読みの上振れ%（2021-10 から 6 か月・基準を変えて）と、残りの風車の最小・中央値・最大"] = {}
    with get_context("spawn").Pool(6, init, (wf, folder)) as pool:
        for b, W in (("2020-09", 12), ("2020-10", 6), ("2019-10", 6)):
            g = dict(pool.map(reading, [(i, [j for j in range(21) if j != i], b, W, "2021-10", 6) for i in range(21)]))
            rest = np.array([v[0][0] for i, v in g.items() if i != T13 and np.isfinite(v[0][0])])
            R["④ T13 の読みの上振れ%（2021-10 から 6 か月・基準を変えて）と、残りの風車の最小・中央値・最大"][f"{b} から {W} か月"] = [P(g[T13][0][0]), P(rest.min()), P(np.median(rest)), P(rest.max())]
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
