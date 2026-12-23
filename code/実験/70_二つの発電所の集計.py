"""段階 16-5：69 の出力から、①閾値・誤報・検知（段階 14 の形）②組の値の揺れ・誤報・検知（段階 15 の形）を出し、2 つの発電所を並べる。当てはめの計算はしない。
- 閾値の作り方は段階 14（`59` の scale・thresholds）と同じ。年の境（2017 年／2018 年）だけを、設計の期間の真ん中に置き換えられるようにした。誤報と検知の数え方は 59 の rates をそのまま使う
- もう一方の発電所で作った閾値を、そのまま当てた時の誤報も数える（その発電所のデータで閾値を作り直せない場面のため）
使い方（.venv/bin/python -I 実験/70_二つの発電所の集計.py に続けて）：
  一基 <出力の JSON（まだ無いもの）> <Hill の設計.csv> <Hill の確かめ.csv> <Pen の設計.csv> <Pen の確かめ.csv>
  組 <出力の JSON（まだ無いもの）> <Hill の組.csv> <Pen の組.csv>
"""
import importlib.util
import json
import os
import sys
from itertools import combinations

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M59, M64, M69 = load("m59", "59_HillOfTowieの確かめ.py"), load("m64", "64_まとめて見る_集計.py"), load("m69", "69_二つの発電所.py")
NAMES = ("HillOfTowie", "Penmanshiel")
WAY = "中央値−そのまま"                                   # 段階 15 で選んだ作り方
SIZES = (1, 2, 3, 4, 6)
M64.SIZES = SIZES
MAIN_W = (3, 6)
MARK = {"Penmanshiel": {3: "2023-04", 6: "2023-01"}}        # 設定の変更の印（2023-05-30〜06-02）を含む最初の期間の始まり。これより前と、ここから後を分けて数える
P = lambda v: round(float(v) * 100, 2) if v is not None and np.isfinite(v) else None


def scale(d, names, shrink=M59.SHRINK):
    """風車ごとの e の大きさ。全体の値に shrink 個ぶん寄せる（59 と同じ式）"""
    g, pool = d.groupby("turbine")["e"], float((d["e"] ** 2).mean())
    s2, n = g.agg(lambda s: (s ** 2).sum()).reindex(names).fillna(0.0), g.size().reindex(names).fillna(0)
    return np.sqrt((s2 + shrink * pool) / (n + shrink))


def thresholds(d, names, half):
    """half＝設計の期間の真ん中（後ろの半分の最初の月）。59 の thresholds の「2018-01」に当たる"""
    d = d[d["e"].notna()]
    if d["cut"].nunique() < 2:
        raise RuntimeError("設計の期間に値のある時期が 2 つ無く、閾値が作れない")
    end = np.array([str(np.datetime64(c, "M") + int(w)) for c, w in zip(d["cut"], d["W"])])
    a, b = d[end <= half], d[d["cut"] >= half]
    if min(a["cut"].nunique(), b["cut"].nunique()) >= 3:
        z = pd.concat([b["e"] / b["turbine"].map(scale(a, names)), a["e"] / a["turbine"].map(scale(b, names))])
        how = "年を分けた尺度"
    else:
        z, how = d["e"] / d["turbine"].map(scale(d, names)), "同じ期間の尺度"
    s, q = scale(d, names), d["e"].quantile([.05, .95])
    return {"風車ごと": (s * -z.quantile(0.05), s * z.quantile(0.95), how), "全基で同じ": (pd.Series(-q[.05], index=names), pd.Series(q[.95], index=names), "")}


def half_of(site):
    a, b = (np.datetime64(x, "M") for x in M69.SITES[site]["design"])
    return str(a + (b - a) // 2)


def conclusions(A):
    """段階 14 の結論に当たるものが、この発電所でも言えるか（先に決めた 4 つ）。A＝rates の表（風車ごとの閾値だけ）"""
    out = {}
    for W in MAIN_W:
        g = A[(A["W"] == W) & (A["閾値"] == "風車ごと")].set_index("入れた低下")
        fa = g.loc[0.0]
        out[f"{W}か月"] = {"①誤報の割合が 5% より大きい（点の値）": bool(fa["割合"] > .05), "①の言い方": fa["誤報の言い方"], "②3% の低下が 8 割以上警報になる": bool(g.loc[.03, "割合"] >= .8),
                          "③1% の低下が警報になるのは半分より少ない": bool(g.loc[.01, "割合"] < .5), "④2% の低下が 8 割以上警報になる": bool(g.loc[.02, "割合"] >= .8)}
    return out


def halves(co, thr, mark):
    """印の前と後で、風車ごとの閾値の警報を数える"""
    out = []
    for W, at in mark.items():
        g = co[(co["W"] == W) & co["e"].notna()]
        hit = g["e"] < -g["turbine"].map(thr[W]["風車ごと"][0])
        for name, m in (("印の前", g["cut"] < at), ("印を含む・後", g["cut"] >= at)):
            for k, h in g[m].groupby("k", sort=False):
                out.append({"W": W, "どちら": name, "時期の数": int(h["cut"].nunique()), "低下%": round(-k * 100, 1), "件": len(h), "警報": int(hit[h.index].sum()), "割合%": P(hit[h.index].mean())})
    return out


def solo(files):
    """files＝{発電所: (設計, 確かめ)}"""
    S, thr = {}, {}
    for site, (de, co) in files.items():
        names = list(M69.SITES[site]["T"])
        de = de[(de["k"] == 0) & de["W"].isin(M59.WS)]
        if set(de["turbine"]) | set(co["turbine"]) != set(names):
            raise RuntimeError(f"{site}：風車の名前が合わない")
        thr[site] = {W: thresholds(g, names, half_of(site)) for W, g in de.groupby("W")}
        bad = [(W, h) for W, t in thr[site].items() for h, v in t.items() if not np.isfinite(np.concatenate([v[0], v[1]])).all()]
        if bad or set(co["W"]) - set(thr[site]):
            raise RuntimeError(f"{site}：閾値が作れない所がある {bad}（誤報 0% と出るのを防ぐために止める）")
        A = M59.rates(co, thr[site])
        base = co[co["k"] == 0]
        S[site] = {"結論に当たるもの": conclusions(A), "値の無い行（低下 0）": {int(W): int(g["e"].isna().sum()) for W, g in base.groupby("W")},
                   "表": [{"W": int(r["W"]), "閾値": r["閾値"], "低下%": round(r["入れた低下"] * 100, 1), "件": int(r["n"]), "警報": int(r["警報"]), "割合%": P(r["割合"]), "区間%（行）": [P(r["行_下"]), P(r["行_上"])],
                          "区間%（風車の数）": [P(r["風車_下"]), P(r["風車_上"])], "区間%（時期の数）": [P(r["時期_下"]), P(r["時期_上"])], "風車": int(r["風車"]), "時期": int(r["時期"]), "言い方": r["誤報の言い方"]} for _, r in A.iterrows()],
                   "閾値%（低い側）": {f"W{W}_{h}": {"中央値": P(v[0].median()), "最小": P(v[0].min()), "最大": P(v[0].max()), "作り方": v[2]} for W, t in thr[site].items() for h, v in t.items()},
                   "揺れ%": {f"W{int(W)}_{n}": {"中央値": P(g["e"].median()), "SD": P(g["e"].std()), "最小": P(g["e"].min()), "最大": P(g["e"].max())}
                           for n, d in (("設計", de), ("確かめ", base)) for W, g in d.groupby("W")},
                   "誤報の内訳": {f"W{W}": {"時期ごと": f.groupby("cut")["x"].sum().to_dict(), "風車ごと": f[f["x"]].groupby("turbine").size().to_dict()}
                             for W in MAIN_W for f in [base[(base["W"] == W) & base["e"].notna()].assign(x=lambda q: q["e"] < -q["turbine"].map(thr[site][W]["風車ごと"][0]))]}}
        if site in MARK:
            S[site]["設定の変更の印の前と後"] = halves(co, thr[site], MARK[site])
    # もう一方の発電所の閾値（全基で同じ）をそのまま当てる
    a, b = files
    S["もう一方の閾値をそのまま当てる"] = []
    for fr, to in ((a, b), (b, a)):
        for W in MAIN_W:
            lim = float(thr[fr][W]["全基で同じ"][0].iloc[0])
            for k, g in files[to][1][files[to][1]["W"] == W].groupby("k", sort=False):
                v = g["e"].dropna()
                S["もう一方の閾値をそのまま当てる"].append({"閾値を作った所": fr, "当てた所": to, "W": W, "閾値%": P(lim), "低下%": round(-k * 100, 1), "件": len(v), "警報": int((v < -lim).sum()), "割合%": P((v < -lim).mean())})
    return S


def table(d, sizes):
    """比べ方 × 年 × 組 × 基の数 ごとの D（64 の table と同じ作り。組の大きさだけ 6 対 8）"""
    out = []
    for (con, y, k), g in d.groupby(["con", "year", "split"]):
        s, c = g[g["role"] == "直した"].sort_values("turbine"), g[g["role"] == "そのまま"]
        if len(s) != M69.TREAT or len(c) != M69.PICK - M69.TREAT:
            raise RuntimeError(f"組の数が合わない：{con}・{y}・{k}（{len(s)}・{len(c)}）")
        for n in sizes:
            ix = list(combinations(range(M69.TREAT), n))
            if len(ix) > M64.PICKS:
                ix = [ix[j] for j in sorted(np.random.default_rng([n, k]).choice(len(ix), M64.PICKS, replace=False))]
            for p in ix:
                D, a = M64.value(s.iloc[list(p)], c, WAY)
                out.append({"con": con, "year": y, "split": k, "G": n, "D": D, "a": a})
    return pd.DataFrame(out)


def groups(files):
    """files＝{発電所: 組の表}"""
    S, T = {}, {s: table(d, SIZES) for s, d in files.items()}
    for s, t in T.items():
        if not t.groupby(["con", "G"])["D"].apply(lambda v: v.notna().any()).all():
            raise RuntimeError(f"{s}：値のある組が 1 つも無い比べ方がある")
    for s, d in files.items():
        ref = {(r["比べ方"], r["基の数"]): r["独立とした時のSD%"] for r in M64.apart(d, WAY)}
        S[s] = [{**r, "独立とした時のSD%": ref[(r["比べ方"], r["基の数"])]} for r in M64.null(T[s])]
    a, b = files
    S["もう一方の閾値をそのまま当てる"] = []
    for fr, to in ((a, b), (b, a)):
        for (con, n), g in T[to].groupby(["con", "G"]):
            v = T[fr][(T[fr]["con"] == con) & (T[fr]["G"] == n)]["D"].dropna()
            lo, up, h = v.quantile(.05), v.quantile(.95), g[g["D"].notna()]
            if not np.isfinite([lo, up]).all() or not len(h):
                raise RuntimeError(f"{fr} → {to}・{con}・{n} 基：閾値か値が無い")
            S["もう一方の閾値をそのまま当てる"].append({"閾値を作った所": fr, "当てた所": to, "比べ方": con, "基の数": int(n), "閾値%": [P(lo), P(up)], "件": len(h), "高い側": int((h["D"] > up).sum()), "低い側": int((h["D"] < lo).sum()),
                                                "年ごとの高い側・低い側": {int(y): [int((x["D"] > up).sum()), int((x["D"] < lo).sum()), len(x)] for y, x in h.groupby("year")}})
    return S


def main():
    what, out, *f = sys.argv[1:]
    d = [pd.read_csv(p) for p in f]
    if what == "一基" and len(d) == 4:
        M64.save(solo({NAMES[0]: (d[0], d[1]), NAMES[1]: (d[2], d[3])}), out)
    elif what == "組" and len(d) == 2:
        M64.save(groups(dict(zip(NAMES, d))), out)
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
