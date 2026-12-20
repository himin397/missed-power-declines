"""段階 14-4：決めた設定で、①誤報と見つける力 ②実際の翼の改修（T13）③全基の改修の後の T13 を 1 回だけ計算する。
手順と期間は `結果/段階14_取り決め_2026-12-16.md`（結果を見る前・指紋あり）のとおり。
- 設定（方式・範囲・閾値の決め方）と閾値は、設計の期間（2017〜2018 年）だけから決めた
- ①は 2019-01〜2021-08 の、変化の記録が無い 21 基。人工の低下は、比べる期間の出力に入れて計算する
- ②の時、残りの 20 基は「同じ時期の変化なし」として並べる（T13 は相手から外す）
使い方：.venv/bin/python -I 実験/59_HillOfTowieの確かめ.py <整理した配列のフォルダ> <出力フォルダ（まだ無いもの）>
"""
import csv
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORKS = os.path.join(os.path.dirname(HERE), "参考", "段階14_HillOfTowie", "Hill_of_Towie_AeroUp_install_dates.csv")


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


H = load("hs", "hot_suitei.py")
METHOD, BAND = "回帰_直前12か月", None            # 設計の結果（範囲は全部）
SHRINK = 10.0                                  # 風車ごとの揺れを、全体の揺れに何個ぶん寄せるか（設計の結果）
YEARS = range(2016, 2025)
KS = (0.0, -0.005, -0.01, -0.02, -0.03, -0.05)
WS = (1, 3, 6, 12)
DESIGN, CONFIRM = ("2017-01", "2019-01"), ("2019-01", "2021-09")
T13 = 12
GOAL, SEEN = 0.05, 0.80                       # 誤報の目標・「見える」とみなす検知の割合
G = {}


def works():
    with open(WORKS, encoding="utf-8") as fh:
        return {H.T.index(r[0]): (r[1], r[2]) for r in list(csv.reader(fh))[1:]}


def off_periods():
    """使わない期間＝作業の最初の日から、最後の日のある月の終わりまで。比べる期間も決める期間も月の始まりで区切るので、
    改修の後の数日（T13 の 2021-09-30）が「改修の前」の側に入らない（Codex 段階 14・1回目の推奨）"""
    return {i: (a, str(np.datetime64(np.datetime64(b, "M") + 1, "D") - 1)) for i, (a, b) in works().items()}


def init(folder, years):
    os.environ["OMP_NUM_THREADS"] = "1"
    D = H.load(folder, years)
    G["dir"] = H.farm_direction(D["yaw"], D["ok"])
    D["ok"] = H.mask_works(D["ok"], off_periods())
    G["D"] = D


def one(job):
    """job＝（風車, 比べる期間の始まりの月, 長さ, 決める期間の始まりの月, 長さ, 相手から外す風車, 入れる変化の並び）"""
    i, cut, W, base, bW, drop, ks = job
    E, B = H.months(cut, W)[0], H.months(base, bW)[0]
    r = H.estimate(G["D"], G["dir"], i, [j for j in range(21) if j != i and j not in drop], E, B, METHOD, BAND, inject=tuple(ks))
    return [{"turbine": H.T[i], "cut": str(cut), "W": W, "base": str(base), "bW": bW, "k": k, **x} for k, x in zip(ks, r)]


def cuts(first, last, W, step=1):
    c, out = np.datetime64(first, "M"), []
    while c + W <= np.datetime64(last, "M"):
        out.append(c)
        c += step
    return out


def plan():
    m = lambda s: np.datetime64(s, "M")
    J = {"設計の揺れ": [(i, c, W, c - 12, 12, (), (0.0,)) for W in (*WS, 9) for c in cuts(*DESIGN, W) for i in range(21)],
         "確かめ": [(i, c, W, c - 12, 12, (), KS) for W in WS for c in cuts(*CONFIRM, W, W) for i in range(21)],
         "T13の改修": [(i, m("2021-10"), W, m("2020-10"), 12, () if i == T13 else (T13,), (0.0,)) for W in (1, 3, 6, 9) for i in range(21)],
         "全基の改修の後": [(i, m("2023-10"), 5, m(b), w, (), (0.0,)) for b, w in (("2020-10", 12), ("2021-10", 9)) for i in range(21)],
         # 上と同じ作り（始まりの差 36 か月・24 か月）を、変化の記録が無い期間で
         "離れた年どうしの揺れ": [(i, m(f"{y}-10"), 5, m(f"{y - g}-10"), w, (), (0.0,)) for g, w, ys in ((3, 12, (2019, 2020)), (2, 9, (2018, 2019, 2020)))
                       for y in ys for i in range(21)]}
    return J


def scale(d, shrink=SHRINK):
    """風車ごとの e の大きさ（二乗平均の平方根）。全体の値に shrink 個ぶん寄せる。行の無い風車は全体の値"""
    g = d.groupby("turbine")["e"]
    pool = float((d["e"] ** 2).mean())
    s2, n = g.agg(lambda s: (s ** 2).sum()).reindex(H.T).fillna(0.0), g.size().reindex(H.T).fillna(0)
    return np.sqrt((s2 + shrink * pool) / (n + shrink))


def thresholds(d):
    """1 つの W の設計の揺れから、閾値（低い側・高い側、どちらも正の数）を 2 通り作る。
    風車ごと＝2017 年で決めた尺度で 2018 年を、2018 年で決めた尺度で 2017 年を割って 5%・95% 点を取り、全部で決めた尺度に掛ける
    （どちらかの年の境が 3 つ未満なら、同じ期間の尺度で割る）"""
    d = d[d["e"].notna()]
    end = [str(np.datetime64(c, "M") + int(w) - 1) for c, w in zip(d["cut"], d["W"])]
    a, b = d[np.array(end) <= "2017-12"], d[d["cut"] >= "2018-01"]
    if min(a["cut"].nunique(), b["cut"].nunique()) >= 3:
        z = pd.concat([b["e"] / b["turbine"].map(scale(a)), a["e"] / a["turbine"].map(scale(b))])
        how = "年を分けた尺度"
    else:
        z, how = d["e"] / d["turbine"].map(scale(d)), "同じ期間の尺度"
    s = scale(d)
    same = lambda v: pd.Series(float(v), index=H.T)
    return {"風車ごと": (s * -z.quantile(0.05), s * z.quantile(0.95), how), "全基で同じ": (same(-d["e"].quantile(0.05)), same(d["e"].quantile(0.95)), "")}


def wilson(p, n, z=1.959964):
    """割合 p を n 回の独立な観察とみた時の 95% 区間（Wilson）。0 回でも上限は 0 にならない"""
    c, h = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def say(ci):
    """誤報の言い方。ci＝{"行"・"風車"・"時期": （下, 上）}。3 つの見方（その数だけ独立な観察があった）の全部で言える時だけ、条件なしで言う"""
    if all(b <= GOAL for _, b in ci.values()):
        return "5% 以下"
    if all(a > GOAL for a, _ in ci.values()):
        return "5% を超えた"
    if ci["行"][1] <= GOAL:
        return "5% 以下（行が独立なら）"
    if ci["行"][0] > GOAL:
        return "5% を超えた（行が独立なら）"
    return "5% 以下とも超えたとも言えない"


def need(e, lim, sens):
    """その行が警報になるのに要る低下の大きさ（k＝使った行の発電量に対する割合）"""
    return (e + lim) / ((1 + e) * sens)


def rates(conf, thr):
    rows = []
    for W, g in conf.groupby("W"):
        for how, (lo, _, _) in thr[W].items():
            for k, h in g.groupby("k", sort=False):
                h = h[h["e"].notna()]
                f = (h["e"] < -h["turbine"].map(lo)).to_numpy()
                ci = {"行": wilson(f.mean(), len(h)), "風車": wilson(f.mean(), h["turbine"].nunique()), "時期": wilson(f.mean(), h["cut"].nunique())}
                rows.append({"W": W, "閾値": how, "入れた低下": round(-k, 4), "n": len(h), "風車": h["turbine"].nunique(), "時期": h["cut"].nunique(), "警報": int(f.sum()),
                             "割合": f.mean(), **{f"{u}_{s}": v for u, c in ci.items() for s, v in zip("下上", c)}, "誤報の言い方": say(ci) if k == 0 else ""})
    return pd.DataFrame(rows)


def seen(A, conf, thr, design):
    """W と閾値ごとに、見える大きさ。誤報が目標を超えた時は「見える大きさ」と書かない"""
    out = {}
    for (W, how), g in A.groupby(["W", "閾値"], sort=False):
        fa = g[g["入れた低下"] == 0].iloc[0]
        hit = g[(g["入れた低下"] > 0) & (g["割合"] >= SEEN)]["入れた低下"]
        h = conf[(conf["W"] == W) & (conf["k"] == 0) & conf["e"].notna()]
        lo = h["turbine"].map(thr[W][how][0])
        s = h["turbine"].map(scale(design[W])) if how == "風車ごと" else 1.0
        again = -(h["e"] / s).quantile(GOAL) * s                  # 参考：この期間の揺れで 5% 点を取り直した閾値
        over = fa["誤報の言い方"].startswith("5% を超えた")
        out[f"W{W}_{how}"] = {"誤報%": round(fa["割合"] * 100, 1), "誤報の言い方": fa["誤報の言い方"],
                             ("この閾値での検知が8割になる低下%（誤報が目標を超えたので、見える大きさとは書かない）" if over else "見える大きさ%（入れた大きさの中で）"):
                             round(float(hit.min()) * 100, 1) if len(hit) else "5 より大きい",
                             "8割が警報になる低下%（細かく）": round(float(need(h["e"], lo, h["sens"]).quantile(SEEN)) * 100, 2),
                             "参考_この期間で5%点を取り直した時%": round(float(need(h["e"], again, h["sens"]).quantile(SEEN)) * 100, 2)}
    return out


def main():
    folder, out = sys.argv[1:3]
    if os.path.exists(out):
        sys.exit(f"止める：出力先が既にある {out}")
    J = plan()
    print({k: len(v) for k, v in J.items()}, flush=True)
    with get_context("spawn").Pool(6, init, (folder, list(YEARS))) as pool:
        R = {k: pd.DataFrame([x for r in pool.map(one, v, chunksize=4) for x in r]) for k, v in J.items()}
    os.makedirs(out)
    for k, d in R.items():
        d.to_csv(os.path.join(out, k + ".csv"), index=False)
    report(R, out)


def report(R, out):
    P = lambda v: round(float(v) * 100, 2)
    design = {W: g[g["e"].notna()] for W, g in R["設計の揺れ"].groupby("W")}
    thr = {W: thresholds(g) for W, g in design.items()}
    conf = R["確かめ"]
    A = rates(conf, thr)
    A.to_csv(os.path.join(out, "まとめ_誤報と見つける力.csv"), index=False)
    S = {"設定": [METHOD, "全部" if BAND is None else "手前", f"寄せ {SHRINK:g}"], "誤報と見える大きさ": seen(A, conf, thr, design),
         "閾値（低い側%）": {f"W{W}_{h}": {"中央値": P(v[0].median()), "最小": P(v[0].min()), "最大": P(v[0].max()), "作り方": v[2]} for W, t in thr.items() for h, v in t.items()}}
    base = conf[(conf["k"] == 0) & conf["e"].notna()]
    for W, g in base.groupby("W"):
        x = g.pivot(index="cut", columns="turbine", values="e")
        S[f"揺れ_W{W}"] = {"n": len(g), "中央値%": P(g["e"].median()), "SD%": P(g["e"].std()), "最小%": P(g["e"].min()), "最大%": P(g["e"].max()),
                         "隣り合う期間の相関（風車ごとの中央値）": round(float(np.nanmedian([x[t].corr(x[t].shift(1)) for t in x])), 2) if len(x) >= 4 else None}
    real = R["T13の改修"]
    for W, g in real.groupby("W"):
        t, o = g[g["turbine"] == "T13"].iloc[0], g[(g["turbine"] != "T13") & g["e"].notna()]
        S[f"T13_W{W}"] = {"e%": P(t["e"]), "90%区間%（設計の揺れの 5%・95% 点を引いたもの）": {h: [P(t["e"] - v[1]["T13"]), P(t["e"] + v[0]["T13"])] for h, v in thr[W].items()},
                          "使った行の発電量が期間全体に占める割合": round(float(t["share"]), 3), "行": int(t["n_e"]),
                          "高い側の閾値%": {h: P(v[1]["T13"]) for h, v in thr[W].items()}, "超えた": {h: bool(t["e"] > v[1]["T13"]) for h, v in thr[W].items()},
                          "同じ時期の残り": {"n": len(o), "中央値%": P(o["e"].median()), "最小%": P(o["e"].min()), "最大%": P(o["e"].max()),
                                      "閾値の外": {h: {"低い側": int((o["e"] < -o["turbine"].map(v[0])).sum()), "高い側": int((o["e"] > o["turbine"].map(v[1])).sum())} for h, v in thr[W].items()}}}
    gap = R["離れた年どうしの揺れ"]
    for (b, w), g in R["全基の改修の後"].groupby(["base", "bW"]):
        t, o = g[g["turbine"] == "T13"].iloc[0], g[(g["turbine"] != "T13") & g["e"].notna()]["e"]
        v = gap[gap["bW"] == w]["e"].dropna()
        v13 = gap[(gap["bW"] == w) & (gap["turbine"] == "T13")]["e"].dropna()
        S[f"2023-10〜2024-02_対_{b}から{w}か月"] = {"T13のe%": P(t["e"]), "90%区間%（下の 5%・95% 点を引いたもの）": [P(t["e"] - v.quantile(.95)), P(t["e"] - v.quantile(.05))], "残りの中央値%": P(o.median()),
                                            "変化の無い年での同じ作り（5%点・95%点）%": [P(v.quantile(.05)), P(v.quantile(.95))], "n": len(v), "そのうち T13%": [P(x) for x in v13]}
    with open(os.path.join(out, "数字.json"), "w", encoding="utf-8") as fh:
        json.dump(S, fh, ensure_ascii=False, indent=1)
    pd.set_option("display.width", 220, "display.max_rows", 200, "display.max_columns", 40)
    B = A.copy()
    for c in ("入れた低下", "割合", "行_下", "行_上", "風車_下", "風車_上", "時期_下", "時期_上"):
        B[c] = (B[c] * 100).round(1)
    print(B.to_string(index=False))
    print(json.dumps(S, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
