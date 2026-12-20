"""段階 27：`109` の出力から、取り決めの A1・A2・A3・B・C を判定する。当てはめはしない。
使い方：.venv/bin/python -I 実験/110_洋上60基の判定.py <109 の出力フォルダ（急.csv・ゆっくり.csv・並び_主.csv・並び_全部.csv）> <位置と開け具合.csv> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M101 = load("m101", os.path.join(HERE, "101_段差を除いた傾き.py"))
M = load("mihari", os.path.join(os.path.dirname(HERE), "道具箱", "mihari.py"))
M59 = M101.A.M69.M63.M59
P, T = M101.P, [f"G{k:03d}" for k in range(1, 61)]
FIRST, DESIGN, CONFIRM, END = "2009-01", "2010-01", "2012-01", "2015-10"
KS, RATES = (0.0, .01, .02, .03), (0.0, .005, .01, .016)
UPDATE, NEAR, HALF = np.datetime64("2015-10-08"), 30, .5
month = lambda v: np.datetime64(v, "M").astype(int)


def a1(d):
    """1 基の急な低下：閾値は 2010〜2011 年の値から（1% 点）・判定は 2012-01 から 3 か月ごと"""
    d = d.assign(i=d["turbine"].map(T.index))
    lim = M.limits(d, range(60), DESIGN, CONFIRM)
    if lim is None:
        return {"できない": "閾値を作る値が足りない"}
    J = [str(np.datetime64(CONFIRM, "M") + k) for k in range(0, month(END) - M.SPAN - month(CONFIRM) + 1, M.STEP)]
    q = d[d["x"].isin(J)]
    lost = q[q["e"].isna()]
    q = q[q["e"].notna()].assign(lim=lambda v: v["i"].map(lim))
    R = {"判定の時期": [J[0], J[-1], len(J)], "判定した数": len(q), "判定できない数（風車ごと）": lost.groupby("turbine").size().to_dict(), "閾値%（最小・中央値・最大）": [P(lim.min()), P(lim.median()), P(lim.max())], "警報": {}}
    for k in KS:
        hit = (1 + q["e"]) * (1 - k) - 1 < -q["lim"]
        R["警報"][f"{k * 100:g}%"] = [int(hit.sum()), len(q), P(hit.mean())]
        if k == 0:
            R["誤報の行"] = [f"{t} {x} {e * 100:+.2f}%" for t, x, e in zip(q["turbine"][hit], q["x"][hit], q["e"][hit])]
            R["参考区間%（その数だけ独立とみた時）"] = {u: [P(v) for v in M59.wilson(hit.mean(), n)] for u, n in (("行", len(q)), ("時期", q["x"].nunique()), ("風車", q["turbine"].nunique()))}
    des = d[(d["x"].map(month) + M.SPAN <= month(CONFIRM)) & d["e"].notna()]
    R["0 からのずれ%（閾値を作った期間 → 判定の期間・風車の中央値）"] = [P(v.groupby("turbine")["e"].apply(lambda s: np.sqrt((s ** 2).mean())).median()) for v in (des, q)]
    f, t3 = R["警報"]["0%"], R["警報"]["3%"]
    R["判定"] = {"誤報が 5% 以下": bool(f[0] <= .05 * f[1]), "3% の検知が 8 割以上": bool(t3[0] >= .8 * t3[1])}
    return R


def a2(d):
    """1 基のゆっくりした低下：その時までのデータだけの閾値（段階 23・道具と同じ）"""
    d = d.assign(i=d["turbine"].map(T.index), a=d["b"].map(month) + 12 * d["g"])
    flat, out = d[d["e"].notna()], []
    for (a, g, i), v in d[(d["a"] >= month(FIRST) + M.LONG) & d["e"].notna()].groupby(["a", "g", "i"]):
        out.append(v.assign(閾値=M.past_limit(flat[flat["a"] + 12 <= a], i, g)))
    q = pd.concat(out)
    q = q[q["閾値"].notna()]
    R = {"g ごと": {}}
    for g, v in q.groupby("g"):
        R["g ごと"][int(g)] = {f"年 {r * 100:g}%": [int(h.sum()), len(v), P(h.mean())] for r in RATES for h in [(1 + v["e"]) * (1 - r * g) - 1 < v["閾値"]]}
    z = [R["g ごと"][g]["年 0%"] for g in R["g ごと"] if g <= 3]
    n = [sum(v[k] for v in z) for k in (0, 1)]
    ok = {g: v["年 1%"][0] >= .8 * v["年 1%"][1] for g, v in R["g ごと"].items() if v["年 1%"][1] >= 30}
    gs = sorted(ok)
    R["低下なしの警報（g＝1〜3）"] = [*n, P(n[0] / n[1])]
    hit = q[(q["e"] < q["閾値"]) & (q["g"] <= 3)]
    R["低下なしの警報の多い風車（g＝1〜3・警報の数）"] = {k: int(v) for k, v in hit["turbine"].value_counts().head(10).items()}
    R["判定"] = {"誤報が 10% 以下": bool(n[0] <= .1 * n[1]), "年 1% が 8 割以上になる最初の g": next((g for k, g in enumerate(gs) if all(ok[h] for h in gs[k:])), None)}
    return R


def a3(d):
    """発電所全体のゆっくりした低下：段差を除いた傾きの中央値（段階 25 と同じ）"""
    base, steps = M101.farm(d, 0.0, True)
    z = np.array([v[0] for v in base.values()])
    S = M101.rms(z)
    raw = np.array([v[0] for v in M101.farm(d, 0.0, False)[0].values()])
    R = {"窓ごとの傾き%（年あたり・風車の数）": {b: [P(v), n] for b, (v, n) in base.items()}, "平均%": P(z.mean()), "S%（年あたり）": P(S), "参考：段差を除かない時の S%": P(M101.rms(raw)), "参考：同・窓ごとの傾き%": [P(v) for v in raw], "警報": {}, "段差の総数": len(steps)}
    for r in RATES:
        g = np.array([v[0] for v in M101.farm(d, r, True)[0].values()])
        R["警報"][f"年 {r * 100:g}%"] = [int((g < -1.645 * S).sum()), len(g)]
    k = R["警報"]["年 1%"]
    R["判定"] = {"年 1% の警報が 8 割以上": bool(k[0] >= .8 * k[1])}
    return R


def slopes(d):
    """窓 × 風車の傾きと段差（mihari と同じ計算）"""
    S = []
    for (b, t), x in d.groupby(["b", "turbine"]):
        x = x.sort_values("まとまり")
        E = x["E"].to_numpy()
        v, q = M.slope(E, x["n"].to_numpy()) if np.isfinite(E).mean() >= M.HAVE else (np.nan, [])
        S.append({"b": b, "i": T.index(t), "傾き": v, "段差": q})
    return S


def b(d):
    """制御の更新（2015-10-08）の前後 30 日に、同じ向きの段差が出た風車の数。ほかの時期に 60 日の幅で一番多かった数も並べる"""
    S = slopes(d)
    M.G["first"] = month(FIRST)
    L = M.merge_steps(S, T, FIRST)
    can = {T[r["i"]] for r in S if np.isfinite(r["傾き"]) and np.datetime64(r["b"], "M").astype("datetime64[D]") + 90 <= UPDATE + NEAR and UPDATE - NEAR <= (np.datetime64(r["b"], "M") + M.LONG).astype("datetime64[D]") - 90}
    who = lambda a, z, s: {r["風車"] for r in L if a <= np.datetime64(r["日"]) <= z and np.sign(r["段差%"]) == s}
    n = {("プラス" if s > 0 else "マイナス"): len(who(UPDATE - NEAR, UPDATE + NEAR, s)) for s in (1, -1)}
    other = []
    for k in range(0, 3287 - 60, 10):
        a = np.datetime64("2009-01-01") + k
        if a + 60 < UPDATE - NEAR or a > UPDATE + NEAR:
            other += [(len(who(a, a + 60, s)), str(a), "プラス" if s > 0 else "マイナス") for s in (1, -1)]
    top = max(n.values())
    days = [r["日"] for r in L if abs((np.datetime64(r["日"]) - UPDATE).astype(int)) <= NEAR]
    big = [r["段差%"] for r in L if abs((np.datetime64(r["日"]) - UPDATE).astype(int)) <= NEAR]
    return {"調べられた風車": len(can), "前後 30 日に段差が出た風車（向きごと）": n, "その日の中央値": sorted(days)[len(days) // 2] if days else None, "その大きさの中央値%": round(float(np.median(big)), 2) if big else None, "ほかの時期の 60 日で一番多かった数": max(other), "段差の総数（まとめた後）": len(L),
            "判定": {"半分以上の風車で、同じ向きの段差": bool(can and top >= HALF * len(can))}}


def spearman(x, y, n=100000, seed=1):
    """順位の相関と、x を入れ替えた時に、これ以下（負の側）になる割合"""
    rx, ry = (pd.Series(v).rank().to_numpy() for v in (x, y))
    rx, ry = ((v - v.mean()) / v.std() for v in (rx, ry))
    r, rg = float((rx * ry).mean()), np.random.default_rng(seed)
    return r, float(np.mean([(rg.permutation(rx) * ry).mean() <= r + 1e-12 for _ in range(n)]))


def c(d, slow, where, n=100000):
    """開け具合の大きい風車ほど、傾きが小さい（速く下がる）か"""
    S = pd.DataFrame([{"turbine": T[r["i"]], "v": r["傾き"]} for r in slopes(d)]).groupby("turbine")["v"].median()
    mate = slow[slow["e"].notna()].groupby("turbine")[["e", "g"]].apply(lambda v: float((v["e"] * v["g"]).sum() / (v["g"] ** 2).sum()))
    open_ = where.set_index("turbine")["open"]
    R = {"風車ごとの傾き%（年あたり・中央値・10% 点・90% 点）": [P(S.median()), P(S.quantile(.1)), P(S.quantile(.9))], "傾きの出た風車": int(S.notna().sum())}
    for name, v in (("主：自分の風速計から（段差を除く）", S), ("参考：相手の風車と比べて", mate)):
        j = pd.DataFrame({"o": open_, "v": v}).dropna()
        r, p = spearman(j["o"], j["v"], n)
        R[name] = {"順位の相関": round(r, 3), "入れ替えてこれ以下になる割合（片側）": p, "風車": len(j), "開け具合 0.4 以上・0 の風車の中央値%": [P(j["v"][j["o"] >= .4].median()), P(j["v"][j["o"] == 0].median())]}
    m = R["主：自分の風速計から（段差を除く）"]
    R["判定"] = {"負の相関で、5% より小さい": bool(m["順位の相関"] < 0 and m["入れ替えてこれ以下になる割合（片側）"] < .05)}
    return R


def main():
    src, pos, out = sys.argv[1:4]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    rd = lambda n: pd.read_csv(os.path.join(src, n + ".csv"))
    d, s = rd("並び_主"), rd("ゆっくり")
    R = {"A1 1 基の急な低下": a1(rd("急")), "A2 1 基のゆっくりした低下": a2(s), "A3 発電所全体のゆっくりした低下": a3(d), "B 制御の更新": b(rd("並び_全部")), "C 開け具合と傾き": c(d, s, pd.read_csv(pos))}
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
