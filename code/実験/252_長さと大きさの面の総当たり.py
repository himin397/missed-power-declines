"""段階 80 の「拾えた」の答え（249）を、どの窓を計算するかを決めずに確かめる：低下を自分の出力に入れて、判定する窓の全部で見込みを学び直し、まとめた警報の数を比べる（取り決め 6 節 3）。
新しい 10 の升目のそれぞれから、元から鳴る風車の（風車・日）を 6 つ・ほかの風車の（風車・日）を発電所ごとに 2 つずつ＝14。合わせて 140 例（種 81）。
配列の読み込みと回帰の形は 221 の部品を使う。249 の部品は、升目の一覧と、答えを作る時だけに使う。1 つでも違えば、表を書かずに失敗で終わる。
使い方：.venv/bin/python -I 実験/252_長さと大きさの面の総当たり.py <結果/生 のフォルダ> <段階 74 の出力フォルダ> <段階 80 の出力フォルダ>   … 総当たり.csv・総当たり.json
"""
import csv
import datetime as dt
import importlib.util
import json
import os
import random
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RING, REST, SEED = 6, 2, 81


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


N = load("m221", "221_段階74の数え直し.py")
KEEP = {}


def every(job):
    """(raw, 発電所, 風車, 始まりの日, 長さ〔0 は終わりまで〕, 低下) → 判定する窓の全部のずれ"""
    if job is None:                                                         # 並列の確かめだけ
        return "every"
    raw, s, i, day, L, drop = job
    if s not in KEEP:
        KEEP.clear()
        KEEP[s] = N.Farm(s, raw)
    F, d = KEEP[s], dt.date.fromisoformat(day)
    a, z, own, t = F.at(d), F.at(d + dt.timedelta(days=L)) if L else 10 ** 12, F.p[:, i].astype(np.float64), np.arange(len(F.p))
    own = np.where((t >= a) & (t < z) & (own < .97 * F.rated), own * (1 - drop), own)
    out = {}
    for k in range(N.PLACE[s][4]):
        x = N.month(N.PLACE[s][3], 3 * k)
        tl, te = F.pick(i, N.first(N.month(x, -12)), N.first(x))[0], F.pick(i, N.first(x), N.first(N.month(x, 6)))[0]
        xl, xe = F.table(i, tl), F.table(i, te)
        keep = ~np.isnan(xl).all(axis=0)
        out[x] = float(own[te].sum() / N.A.M.fit(xl[:, keep], own[tl]).predict(xe[:, keep]).sum() - 1)
    return out


def many(jobs):
    with get_context("spawn").Pool(6) as pool:
        return pool.map(every, jobs, chunksize=1)


def count(site, marks):
    bell = [N.month(N.PLACE[site][3], 3 * k) in marks for k in range(N.PLACE[site][4])]
    return sum(b and not (k and bell[k - 1]) for k, b in enumerate(bell))


def main():
    if sys.argv[1:] == ["並列"]:
        print("並列", many([None, None]))
        return
    raw, top, out = sys.argv[1:]
    if any(os.path.exists(os.path.join(out, "総当たり" + e)) for e in (".csv", ".json")):
        sys.exit("止める：出力が既にある")
    os.environ["OMP_NUM_THREADS"] = "1"
    M = load("m249", "249_長さと大きさの面.py")
    rd = lambda f: pd.read_csv(os.path.join(out, f), dtype={"x": str, "日": str})
    W, _, bell = rd("窓.csv"), None, None
    B, lims, bell, _ = M.before(raw, top)
    extra = rd("後の窓.csv") if os.path.exists(os.path.join(out, "後の窓.csv")) else None
    F = M.found(W, bell, extra)
    val = {(s, i, t, L, d, x): e for v in ([W] if extra is None else [W, extra]) for s, i, t, L, d, x, e in v[["site", "i", "日", "長さ", "低下", "x", "e"]].itertuples(index=False)}
    random.seed(SEED)
    days = sorted({k[:3] for k in F})
    jobs = []
    for L, d in [c for c in M.CELLS if c not in M.KNOWN]:
        pick = random.sample([k for k in days if bell[k[:2]]], RING) + [k for s in N.PLACE for k in random.sample([k for k in days if k[0] == s and not bell[k[:2]]], REST)]
        jobs += [(raw, s, i, t, L, d) for s, i, t in pick]
    order = sorted(range(len(jobs)), key=lambda n: list(N.PLACE).index(jobs[n][1]))          # 同じ発電所を続けて（配列を読み直さない）
    R = dict(zip(order, many([jobs[n] for n in order])))
    rows, bad, windows, inside = [], [], 0, 0
    for n, (_, s, i, t, L, d) in enumerate(jobs):
        e = R[n]
        if set(e) != set(M.A.windows(s)) or not all(np.isfinite(v) for v in e.values()):
            raise SystemExit(f"止める：総当たりの窓が足りないか、値の無い窓がある {s}")
        lim, mine = -lims[s][i], F[s, i, t, L, d]
        for x, v in e.items():
            if (s, i, t, L, d, x) in val:
                windows += 1
                if not abs(val[s, i, t, L, d, x] - v) <= 1e-9:
                    bad.append(("窓のずれ", s, i, t, L, d, x, v, val[s, i, t, L, d, x]))
            if L and dt.date.fromisoformat(t) + dt.timedelta(days=L) < N.first(x) and N.first(N.month(x, -12)) < dt.date.fromisoformat(t) + dt.timedelta(days=L) and N.first(x) > dt.date.fromisoformat(t):
                inside += 1
        brute = count(s, {x for x, v in e.items() if v < lim}) > count(s, bell[s, i])
        rows.append({"発電所": s, "風車": i, "日": t, "長さ": L, "低下": d, "元から鳴る": int(bool(bell[s, i])), "総当たり": int(brute), "249": int(mine)})
        if brute != mine:
            bad.append(("答え", *rows[-1].values()))
    if bad or len(rows) != 10 * (RING + REST * len(N.PLACE)):
        for b in bad[:20]:
            print("違う", b)
        raise SystemExit(f"止める：総当たりと違う {len(bad)}・例 {len(rows)}（表は書かない）")
    J = {"例": len(rows), "同じ": len(rows), "元から鳴る風車の例": sum(r["元から鳴る"] for r in rows), "拾えた例": sum(r["総当たり"] for r in rows), "照らした窓": windows, "うち全部の窓": sum(len(R[n]) for n in R), "学ぶ 12 か月の途中で低下が終わる窓": inside, "違い": 0}
    json.dump(J, open(os.path.join(out, "総当たり.json"), "w", encoding="utf-8"), ensure_ascii=False)
    with open(os.path.join(out, "総当たり.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
    print(J)


if __name__ == "__main__":
    main()
