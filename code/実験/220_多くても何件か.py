"""段階 74：見張れた年数と警報の数から、95% の上限を出す。当てはめはしない。決まり＝取り決めの 4.2・5・6 節。
使い方：.venv/bin/python -I 実験/220_多くても何件か.py <結果/生 のフォルダ> <段階 74 の出力フォルダ（元.csv・いつ.csv・目隠し.json がある）> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import beta, chi2

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


A = load("m218", os.path.join(HERE, "218_急な低下はいつ始まっても拾えるか.py"))
MISS, MAIN, RATE, GAP = .05, .03, .01, 3


def same(k, S):
    """①どの風車でも同じ率：平均 S × λ のポアソン分布で、k 件以下が 5% になる λ"""
    return float(chi2.ppf(1 - MISS, 2 * (k + 1)) / 2 / sum(S)) if sum(S) > 0 else None


def at_most(k, S, lam):
    """率が風車ごとに、平均 lam の指数分布でばらつく時に、合わせて k 件以下になる確率（風車ごとの件数は幾何分布になる）"""
    p = np.zeros(k + 1)
    p[0] = 1.0
    for s in S:
        u = lam * s / (1 + lam * s)
        p = np.convolve(p, (1 - u) * u ** np.arange(k + 1))[:k + 1]
    return float(p.sum())


def mixed(k, S):
    """②起きやすさが風車ごとに違う：同じく 5% になる λ"""
    S = [s for s in S if s > 0]
    if not S:
        return None
    top = 1.0
    while at_most(k, S, top) > MISS:
        top *= 2
        if top > 1e9:
            return None                                                     # 風車が少なく、どこまで上げても 5% にならない
    return float(brentq(lambda v: at_most(k, S, v) - MISS, 0, top, xtol=1e-13, rtol=1e-13))


def bound(k, S, loose=1.0):
    """S＝風車ごとの見張れた年数。大きい方が主"""
    S = [float(s) * loose for s in S]
    a, b = same(k, S), mixed(k, S)
    return {"警報": int(k), "見張れた年数": sum(S), "点の値（警報 ÷ 見張れた年数）": k / sum(S) if sum(S) > 0 else None, "①同じ率": a, "②ばらつく率": b, "上限（1 基 1 年あたり）": max(a, b) if a is not None and b is not None else None}


def merge(hits):
    """同じ風車の、3 か月ずつ続く窓の警報を 1 つにまとめた数。hits＝[(風車, 窓の頭)]"""
    n = 0
    for i in {h[0] for h in hits}:
        m = sorted(int(np.datetime64(x, "M").astype(int)) for j, x in hits if j == i)
        n += 1 + sum(b - a > GAP for a, b in zip(m, m[1:]))
    return n


def share(m, N):
    """見張れている N 基のうち m 基以下しか鳴らない確率が 5% になる割合（Clopper–Pearson の上の端）"""
    return None if not N else 1.0 if m >= N else float(beta.ppf(1 - MISS, m + 1, N - m))


def fast(B, W, lims, loose):
    """見積もり 1。lims＝{発電所: 風車の番号 → 閾値}・loose＝相手も一緒に下がる時に、拾える数が何倍になったか（1 より大きければ 1）"""
    if not (np.isfinite(B["e"]).all() and np.isfinite(W["e"]).all()):
        raise SystemExit("止める：値の無い窓がある（「鳴らなかった」と「判定できなかった」を分ける決まりが無い）")
    k, watched, S = {}, {}, {}
    for site, s in A.SITES.items():
        b = B[B["site"] == site]
        k[site] = merge([(i, x) for i, x, e in zip(b["i"], b["x"], b["e"]) if e < -lims[site][i]])
        for drop in A.DROPS:
            w = W[(W["site"] == site) & np.isclose(W["低下"], drop)].groupby(["i", "日"]).agg(年=("年", "first"), 拾えた=("新しく", "any"))
            watched[site] = float(w["年"].sum())
            by = (w["年"] * w["拾えた"]).groupby("i").sum()
            if set(by.index) != set(range(len(s["T"]))):
                raise SystemExit("止める：くじの日の無い風車がある")
            S[site, drop] = by.sort_index().tolist()
    R = {"警報の数（まとめた後）": k, "見張った年数（風車 × 年）": watched, "警報 ÷ 見張った年数": sum(k.values()) / sum(watched.values()), "同・段階 17 の数え方（鳴った窓の割合 × 年 4 回）": sum(int((b["e"] < -b["i"].map(lims[s])).sum()) for s, b in B.groupby("site")) / len(B) * 12 / A.STEP, "低下の大きさごと": {}}
    for drop in sorted(A.DROPS):
        each = {s: S[s, drop] for s in A.SITES}
        pool = lambda keep, v=1.0: bound(sum(k[s] for s in keep), [x for s in keep for x in each[s]], v)
        R["低下の大きさごと"][f"{drop * 100:g}%"] = {
            "拾える割合": {s: sum(v) / watched[s] for s, v in each.items()}, "4 か所": pool(list(A.SITES), min(loose, 1.0)), "4 か所（1 基だけが下がるとした時）": pool(list(A.SITES)),
            "発電所ごと": {s: pool([s], min(loose, 1.0)) for s in A.SITES}, "1 か所ずつ抜いた": {s: pool([t for t in A.SITES if t != s], min(loose, 1.0)) for s in A.SITES}}
    sizes = [R["低下の大きさごと"][f"{d * 100:g}%"]["拾える割合"] for d in sorted(A.DROPS)]
    R["低下が大きいほど、どこでも拾える割合が下がらない"] = all(a[s] <= b[s] for a, b in zip(sizes, sizes[1:]) for s in A.SITES)
    return R


def pairs(raw):
    """年どうしの比べの、判定した組の全部（段階 27 の 114 と同じ閾値と s）。前の段階の警報の数と違えば止まる"""
    M114 = load("m114", os.path.join(HERE, "114_定格より下だけの低下.py"))
    J = json.load(open(os.path.join(raw, "段階27", "定格より下だけ_直し.json"), encoding="utf-8"))
    out, mon = [], M114.mon
    for site, s in A.SITES.items():
        if s["key"]:
            key, folder, first, _, f2, begin, _ = M114.SITES[s["name"]]
            B = M114.table_of(raw, key, folder, first)[0]
            d = pd.read_csv(os.path.join(raw, f2)).rename(columns={"n_e": "n"})
            d = d[d["r"] == 0]
        else:
            n = int((np.datetime64("2015-10-01") - np.datetime64("2008-01-01")).astype(int)) * 144
            D = {k: np.array(np.load(os.path.join(raw, s["folder"], f + ".npy"), mmap_mode="r")[:n]) for k, f in (("power", "power"), ("wind", "wind"), ("yaw", "yaw"), ("ok", "ok_主"))}
            B, d, begin = M114.Below(D, "2008-01-01", s["rated"]), pd.read_csv(os.path.join(raw, "段階27", "ゆっくり.csv")), M114.J.FIRST
        d = d[d["e"].notna()].assign(i=lambda v: v["turbine"].map(s["T"].index), a=lambda v: v["b"].map(mon) + 12 * v["g"])
        q = pd.concat([v.assign(閾値=M114.M.past_limit(d[d["a"] + 12 <= a], i, g)) for (a, g, i), v in d[d["a"] >= mon(begin) + M114.M.LONG].groupby(["a", "g", "i"])])
        q = q[q["閾値"].notna()]
        q = M114.attach(q, B, [np.datetime64(int(a), "M") for a in q["a"]], 12)
        old = J[s["name"]]["1 基のゆっくりした低下（g ごと。全部の行・定格より下だけ・その%）"]
        for g in (2, 3):
            v = q[q["g"] == g]
            got = [len(v)] + [int(((1 + v["e"]) * (1 - r * g * v["s"]) - 1 < v["閾値"]).sum()) for r in (0, .005, .01, .016)]
            want = [old[str(g)]["数"]] + [old[str(g)][f"年 {r:g}%"][1] for r in (0, .5, 1, 1.6)]
            if got != want:
                raise SystemExit(f"止める：{site} の {g} 年離れの数が、段階 27 と違う {got} {want}")
        out.append(q.assign(site=site)[["site", "i", "g", "a", "e", "閾値", "s"]])
    return pd.concat(out, ignore_index=True)


def slow(Q, g, last=True):
    """見積もり 2：1 基につき 1 回だけ（g 年離れた組のうち、いちばん新しい組。last が偽なら、いちばん古い組）"""
    q = Q[Q["g"] == g].sort_values("a").groupby(["site", "i"], as_index=False)
    q = q.last() if last else q.first()
    R = {"風車": {s: int((q["site"] == s).sum()) for s in A.SITES}, "鳴った風車": {s: int((v["e"] < v["閾値"]).sum()) for s, v in ((s, q[q["site"] == s]) for s in A.SITES)},
         "鳴った風車の名前": [f"{s} {A.SITES[s]['T'][int(i)]}" for s, i, e, t in zip(q["site"], q["i"], q["e"], q["閾値"]) if e < t], "低下の速さごと": {}}
    for r in (.005, .01, .016):
        seen = (1 + q["e"]) * (1 - r * g * q["s"]) - 1 < q["閾値"]
        N = {s: int(seen[q["site"] == s].sum()) for s in A.SITES}
        m = R["鳴った風車"]
        R["低下の速さごと"][f"年 {r * 100:g}%"] = {"見張れている風車": N, "4 か所": {"鳴った": sum(m.values()), "見張れている": sum(N.values()), "上限（割合）": share(sum(m.values()), sum(N.values()))},
                                                  "1 か所ずつ抜いた上限（割合）": {s: share(sum(v for t, v in m.items() if t != s), sum(v for t, v in N.items() if t != s)) for s in A.SITES},
                                                  "発電所ごとの上限（割合）": {s: share(m[s], N[s]) for s in A.SITES}}
    return R


def main():
    raw, folder, out = sys.argv[1:]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    rd = lambda f: pd.read_csv(os.path.join(folder, f), dtype={"x": str, "日": str})
    B, W, K = rd("元.csv"), rd("いつ.csv"), json.load(open(os.path.join(folder, "目隠し.json"), encoding="utf-8"))
    A.check(B, raw)
    Q = pairs(raw)
    Q.to_csv(os.path.join(folder, "年どうし.csv"), index=False)
    f = fast(B, W, {s: A.limits(s, raw)[0] for s in A.SITES}, K["比（拾えた ÷ 1 基だけなら拾えた）"])
    new, old = slow(Q, 3), slow(Q, 3, False)
    ends = {k: v["低下の速さごと"][f"年 {RATE * 100:g}%"]["4 か所"]["上限（割合）"] for k, v in (("新しい組", new), ("古い組", old))}
    m = f["低下の大きさごと"][f"{MAIN * 100:g}%"]
    R = {"判定：答えを隠した低下を、予想どおりに拾えるか": {k: K[k] for k in ("答え", "境目", "差", "拾えた数", "低下の数", "予想の数", "1 基だけなら拾えた数", "比（拾えた ÷ 1 基だけなら拾えた）")},
         "見積もり 1 の主（1 基 1 年あたりの上限）": m["4 か所"]["上限（1 基 1 年あたり）"], "見積もり 1：急な低下": f,
         "見積もり 2 の主（風車の割合の上限・新しい組と古い組の大きい方）": max(ends.values()), "見積もり 2：ゆっくりした低下": {"3 年離れ・いちばん新しい組": new, "3 年離れ・いちばん古い組": old, "2 年離れ・いちばん新しい組": slow(Q, 2)}}
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
