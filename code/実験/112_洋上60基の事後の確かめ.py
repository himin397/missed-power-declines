"""段階 27 の判定（110）を、疑う側から確かめる。取り決めには無い＝参考。書いたのは、判定を出す前（2026-12-17 19 時ごろ）。
1. A1・A2 の警報を、道具（mihari.py）も 110 も使わずに数え直す
2. A1 の誤報が、同じ時期・同じ風車に固まっていないか
3. C：開け具合の向きを、決めた 170〜280 度から 10 度ずつ回した 36 通りで、傾きとの順位の相関を出す（決めた向きだけが目立つか。風車の間の入れ替えは、近い風車どうしが似ることを無視するので、別の見積もりとして）
4. C：東西・南北に沿った一様な変わり方を除いた後・段差のあった風車を除いた後・窓ごと・段差を除かない時の相関
使い方：.venv/bin/python -I 実験/112_洋上60基の事後の確かめ.py <109 の出力フォルダ> <位置と開け具合.csv> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m110", os.path.join(HERE, "110_洋上60基の判定.py"))
J = importlib.util.module_from_spec(s_)
s_.loader.exec_module(J)
P, T = J.P, J.T


def open_share(x, y, first, width=110, far=1600.0, side=15.0):
    """first 度から width 度のうち、風上 far m 以内・左右 side 度以内に別の風車が無い向きの割合（106 と同じ決まりを、配列で書いたもの）"""
    d = np.deg2rad(np.arange(first, first + width))
    dx, dy = x[None, :] - x[:, None], y[None, :] - y[:, None]               # [i, j]＝風車 i から見た j
    out = np.zeros(len(x))
    for a in d:
        along, across = dx * np.sin(a) + dy * np.cos(a), np.abs(dx * np.cos(a) - dy * np.sin(a))
        hit = (along > 0) & (along <= far) & (across <= along * np.tan(np.deg2rad(side)))
        out += ~hit.any(1)
    return out / width


def rank_corr(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    x, y = (pd.Series(np.asarray(v)[ok]).rank() for v in (a, b))
    return float(np.corrcoef(x, y)[0, 1]) if x.nunique() > 1 and y.nunique() > 1 else np.nan


def recount_a1(d):
    """急な低下：閾値の式を、説明の文から書き直したもの。返り値は低下 k ごとの警報の数と、判定した数"""
    d = d.copy()
    d["m"] = pd.PeriodIndex(d["x"], freq="M").year * 12 + pd.PeriodIndex(d["x"], freq="M").month - 1
    A, C, Z = 2010 * 12, 2012 * 12, 2015 * 12 + 9                           # 2010-01・2012-01・2015-10
    g = d[(d["m"] + 6 <= C) & d["e"].notna()]
    half = A + (C - A) // 2

    def size(v):
        pool = (v["e"] ** 2).sum() / len(v)
        return {t: np.sqrt(((v.loc[v["turbine"] == t, "e"] ** 2).sum() + 10 * pool) / ((v["turbine"] == t).sum() + 10)) for t in T}
    u, v = g[g["m"] + 6 <= half], g[g["m"] >= half]
    su, sv, sa = size(u), size(v), size(g)
    z = [e / su[t] for e, t in zip(v["e"], v["turbine"])] + [e / sv[t] for e, t in zip(u["e"], u["turbine"])]
    q = np.quantile(z, .01)
    w = d[(d["m"] >= C) & (d["m"] + 6 <= Z) & ((d["m"] - C) % 3 == 0) & d["e"].notna()]
    return {f"{k * 100:g}%": int(sum((1 + e) * (1 - k) - 1 < q * sa[t] for e, t in zip(w["e"], w["turbine"]))) for k in J.KS}, len(w), w.assign(hit=[e < q * sa[t] for e, t in zip(w["e"], w["turbine"])])


def recount_a2(d):
    """ゆっくりした低下：g ごとの [低下なしの警報, 年 1% の警報, 数]"""
    d = d[d["e"].notna()].copy()
    d["a"] = [int(b[:4]) * 12 + int(b[5:7]) - 1 + 12 * g for b, g in zip(d["b"], d["g"])]
    out = {}
    for r in d[d["a"] >= 2012 * 12].itertuples():
        p = d[(d["a"] + 12 <= r.a) & (d["turbine"] != r.turbine)]
        if not len(p):
            continue
        q = np.quantile(p["e"] / np.sqrt(p["g"]), .05)
        if q < 0:
            n = out.setdefault(int(r.g), [0, 0, 0])
            n[0] += r.e < q * np.sqrt(r.g)
            n[1] += (1 + r.e) * (1 - .01 * r.g) - 1 < q * np.sqrt(r.g)
            n[2] += 1
    return {g: [int(v) for v in n] for g, n in sorted(out.items())}


def checks(src, pos):
    rd = lambda n: pd.read_csv(os.path.join(src, n + ".csv"))
    a, n, w = recount_a1(rd("急"))
    R = {"1. 数え直し": {"A1 の警報（低下ごと）": a, "A1 の判定した数": n, "A2 の g ごと［低下なし・年 1%・数］": recount_a2(rd("ゆっくり"))}}
    h = w[w["hit"]]
    R["2. A1 の誤報の固まり"] = {"時期ごと": h["x"].value_counts().sort_index().to_dict(), "風車ごと": h["turbine"].value_counts().to_dict(), "その時期の 60 基のずれの中央値%": {x: P(v["e"].median()) for x, v in w.groupby("x")}}
    where = pd.read_csv(pos).set_index("turbine").loc[T]
    x, y, o = (where[k].to_numpy(float) for k in ("easting", "northing", "open"))
    S = pd.DataFrame([{"b": r["b"], "turbine": T[r["i"]], "v": r["傾き"], "段": len(r["段差"])} for r in J.slopes(rd("並び_主"))])
    v = S.groupby("turbine")["v"].median().reindex(T).to_numpy()
    if not np.allclose(open_share(x, y, 170), o, atol=.001):
        raise SystemExit("止める：開け具合の書き直しが、元の表と合わない")
    turn = {k: rank_corr(open_share(x, y, k), v) for k in range(0, 360, 10)}
    main_ = turn[170]
    R["3. 向きを回した時の順位の相関（始まりの角度ごと）"] = {"決めた向き（170〜280 度）": round(main_, 3), "36 通りのうち、決めた向きと同じか小さいもの": int(sum(q <= main_ + 1e-12 for q in turn.values() if np.isfinite(q))), "一番小さい": min((round(q, 3), k) for k, q in turn.items() if np.isfinite(q)), "一番大きい": max((round(q, 3), k) for k, q in turn.items() if np.isfinite(q)), "全部": {k: round(q, 3) for k, q in turn.items()}}
    ok = np.isfinite(v)
    X = np.column_stack([np.ones(ok.sum()), x[ok] - x.mean(), y[ok] - y.mean()])
    flat = lambda q: q - X @ np.linalg.lstsq(X, q, rcond=None)[0]
    calm = S.groupby("turbine")["段"].sum().reindex(T).to_numpy() == 0
    one = lambda q: rank_corr(o, q.set_index("turbine")["v"].reindex(T).to_numpy())
    E = rd("並び_主")
    raw = {}
    for (b, t), g in E.groupby(["b", "turbine"]):
        g = g.sort_values("まとまり")
        if np.isfinite(g["E"]).mean() >= J.M.HAVE:
            raw.setdefault(t, []).append(J.M101.slope(g["E"].to_numpy(), g["n"].to_numpy(), False)[0])
    R["4. C の相関の、別の数え方"] = {"傾きと東西・南北の座標": [round(rank_corr(x, v), 3), round(rank_corr(y, v), 3)], "東西・南北に沿った一様な変わり方を除いた後": round(rank_corr(flat(o[ok]), flat(v[ok])), 3),
                              "段差の無かった風車だけ": [round(rank_corr(o[calm], v[calm]), 3), int(calm.sum())], "窓ごと": {b: round(one(q), 3) for b, q in S.groupby("b")}, "段差を除かない傾き": round(rank_corr(o, np.array([np.median(raw[t]) if t in raw else np.nan for t in T])), 3)}
    return R


if __name__ == "__main__":
    src, pos, out = sys.argv[1:4]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    R = checks(src, pos)
    json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))
