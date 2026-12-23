"""段階 58：自分の風速計の物差し（段階 22・1 年離れ）で、比べる 12 か月の風速計の読みが全部の風車で δ だけ動いたら、ずれ E と警報はどう変わるか（陸上 3 か所）。
①低下が無いのに鳴るか ②本当の低下を隠すか ③読みの 1% は、定格より下の出力の何 % の低下と同じ大きさに見えるか。
作り：段階 22 の `92` と同じ行・同じ回帰で基準の 12 か月を学び、比べる 12 か月の風速だけを (1＋δ) 倍して見込みを出し直す。出力の低下 k は、10 分の出力が定格の 97% より低い行だけに入れる（段階 27・56 と同じ）。
  風車ごとのずれ＝実際 × (1−k·s) ÷ 見込み(δ) − 1、発電所全体のずれ E＝風車の中央値。閾値＝段階 22 と同じ −1.645 × S（δ＝0・k＝0 の同じ組から）
取り決め＝`結果/段階58_読みが動いた時の感度_取り決め_2026-12-19.md`
【直し 2026-12-19・Codex round-65 の推奨】判定（1.85%）・境目・2 割の線を、丸めた値でなく丸める前の値（`_換算の丸め前%`・`_平均曲線の丸め前%`）で見る。前は 1.846% でも 1.85 に丸めて「はい」になりえた（今回の答えは同じ）
使い方：.venv/bin/python -I 実験/162_読みが動いた時の感度.py <気象のフォルダ> <結果/生 のフォルダ> <出力のフォルダ（まだ無いもの）> [並列の数（既定 5）]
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


C = load("m92", "92_自分の風速計を物差しにする.py")
A, P = C.A, C.P
TOP, DELTAS, KS = .97, (-.02, -.01, -.005, 0.0, .005, .01, .02), (0.0, .01, .02, .03, .037)
HEAVY, SWITCH = .037, "2018-04"                                             # 重い侵食（P40）にあたる一律の低下・Hill の風速計の尺度が変わった月
FOLDER = {"HillOfTowie": os.path.join("段階14", "配列2"), "Penmanshiel": os.path.join("段階17", "配列_Pen2"), "Kelmarsh": os.path.join("段階17", "配列_Kel3")}
KEY = ["b", "a", "turbine"]


def init(*a):
    C.init(*a)


def curve(v, p, width=.5, least=20):
    """基準の年の、風速の帯（0.5 m/s）ごとの平均の風速と平均の出力。行の少ない帯は使わない（回帰とは別に、出力曲線の傾きから換算を出すため）"""
    k = np.floor(np.asarray(v, float) / width).astype(int)
    n = np.bincount(k)
    ok = n >= least
    return np.bincount(k, v)[ok] / n[ok], np.bincount(k, p)[ok] / n[ok]


def one(job):
    """（風車, 基準の始まり, 比べる始まり）→ 92 の one と同じ 実際・見込み と、s・δ ごとの見込み"""
    i, b, a = job
    G = C.G
    x = lambda t, d: np.column_stack([G["wind"][t, i] * (1 + d) if d else G["wind"][t, i], G["common"][t]])
    y = lambda t: G["power"][t, i].astype(float)
    tb, te = C.rows(b, 12, i), C.rows(a, 12, i)
    r = {"b": b, "a": a, "turbine": G["h"].T[i], "n_b": len(tb), "n_e": len(te), "実際": np.nan, "s": np.nan, **{f"見込み_{d:g}": np.nan for d in DELTAS}, **{f"曲線_{d:g}": np.nan for d in DELTAS if d}}
    if len(tb) >= C.LEAST and len(te) >= C.LEAST:
        m, v = A.fit(x(tb, 0.0), y(tb)), y(te)
        cv, cp = curve(G["wind"][tb, i], y(tb))
        w = G["wind"][te, i].astype(float)
        f0 = np.interp(w, cv, cp).sum()
        r.update({f"曲線_{d:g}": float(np.interp(w * (1 + d), cv, cp).sum() / f0) for d in DELTAS if d})
        r.update(実際=float(v.sum()), s=float(v[v < TOP * float(G["h"].RATED)].sum() / v.sum()), **{f"見込み_{d:g}": float(m.predict(x(te, d)).sum()) for d in DELTAS})
    return r


def plan(site):
    """段階 22 の g＝1 の組（基準 12 か月・1 年離れ）"""
    return [(i, b, after[0][1]) for r, i, b, W, after in A.plan_years(site) if r == "両方" and after and after[0][0] == "g1"]


def same_as_22(d, old):
    """流し直した行が、段階 22 の CSV（g1）と全部同じか。違えば止める"""
    o = old[old["名前"] == "g1"].set_index(KEY).sort_index()
    x = d.set_index(KEY).sort_index()
    if not x.index.equals(o.index):
        raise SystemExit("止める：組が段階 22 と違う")
    for c, k in (("n_b", "n_b"), ("n_e", "n_e"), ("実際", "実際"), ("見込み_0", "見込み")):
        if not np.allclose(x[c].to_numpy(float), o[k].to_numpy(float), rtol=1e-12, atol=0, equal_nan=True):
            raise SystemExit(f"止める：{k} が段階 22 と違う")
    return len(x)


def shift(d, delta, k):
    """組ごとの発電所全体のずれ E（風車の中央値）"""
    e = d["実際"] * (1 - k * d["s"]) / d[f"見込み_{delta:g}"] - 1
    return e.groupby([d["b"], d["a"]]).median()


def crossing(b):
    b, c = (np.datetime64(v, "M") for v in (b, SWITCH))
    return bool(b < c < b + 24)


def bent_by(c):
    """比例からのずれ（丸め前）：0.5% の 2 倍・2% の半分 が、1% の換算から何割ずれるか の大きい方"""
    return max(abs(2 * c["+0.5%"] / c["+1%"] - 1), abs(c["+2%"] / 2 / c["+1%"] - 1))


def ratios(c):
    """換算 c が、読みの動き δ に比例しているか・＋と−で同じか"""
    return {"0.5% の 2 倍 ÷ 1%": round(2 * c["+0.5%"] / c["+1%"], 2), "2% の半分 ÷ 1%": round(c["+2%"] / 2 / c["+1%"], 2), "−1% の大きさ ÷ +1%": round(-c["-1%"] / c["+1%"], 2)}


def table(d):
    """δ × k ごとの警報の数と、読みの動きの換算"""
    E0 = shift(d, 0.0, 0.0)
    S = float(np.sqrt((E0 ** 2).mean()))
    t, n = -1.645 * S, len(E0)
    R = {"組": n, "S%": P(S), "閾値%": P(t), "警報の数（行＝読みの動き δ・列＝低下 k）": {f"{100 * x:+g}%": {f"{100 * k:g}%": int((shift(d, x, k) < t).sum()) for k in KS} for x in DELTAS}}
    R["読みの動きによるずれの変化（ポイント・中央値・最小・最大）"], R["同じずれになる、定格より下の低下%（風車ごとの中央値・10〜90 点）"] = {}, {}
    for x in DELTAS:
        if x:
            v = (shift(d, x, 0.0) - E0).to_numpy()
            R["読みの動きによるずれの変化（ポイント・中央値・最小・最大）"][f"{100 * x:+g}%"] = [P(f(v)) for f in (np.median, np.min, np.max)]
            q = (1 - d["見込み_0"] / d[f"見込み_{x:g}"]) / d["s"]                  # 実際(1−k·s)/見込み0 ＝ 実際/見込みδ を満たす k
            R["同じずれになる、定格より下の低下%（風車ごとの中央値・10〜90 点）"][f"{100 * x:+g}%"] = [P(np.percentile(q, p)) for p in (50, 10, 90)]
            z = float(np.median((1 - 1 / d[f"曲線_{x:g}"]) / d["s"]))
            R.setdefault("同じ換算を、基準の年の風速の帯ごとの平均曲線から出した値%（中央値）", {})[f"{100 * x:+g}%"] = P(z)
            R.setdefault("_換算の丸め前%", {})[f"{100 * x:+g}%"] = 100 * float(np.percentile(q, 50))
            R.setdefault("_平均曲線の丸め前%", {})[f"{100 * x:+g}%"] = 100 * z
    R["比例の確かめ（回帰）"] = ratios(R["_換算の丸め前%"])
    R["比例の確かめ（平均曲線）"] = ratios(R["_平均曲線の丸め前%"])
    return R


def crossed(d):
    """Hill の、2018-04 の変化をまたぐ組だけ：読みの動き δ ごとの、低下なしのずれ（組の中央値・最小・最大）と警報の数。閾値は全部の組から"""
    t = -1.645 * float(np.sqrt((shift(d, 0.0, 0.0) ** 2).mean()))
    x = d[d["b"].map(crossing)]
    return {f"{100 * v:+g}%": {"ずれ%（中央値・最小・最大）": [P(f(shift(x, v, 0.0))) for f in (np.median, np.min, np.max)], "警報・組": [int((shift(x, v, 0.0) < t).sum()), len(shift(x, v, 0.0))]} for v in DELTAS}


def reading(R):
    """判定 3 に添える言い方（計算の前に決めた決まり。判定そのものは変えない）"""
    c = {s: R[s]["_換算の丸め前%"]["+1%"] for s in R}
    bent = {s: bool(bent_by(R[s]["_換算の丸め前%"]) >= .2) for s in R}
    far = {s: bool(abs(R[s]["_平均曲線の丸め前%"]["+1%"] / c[s] - 1) >= .2) for s in R}
    return {"判定 3：境目（1.65〜2.05%）の発電所": [s for s in R if 1.65 <= c[s] <= 2.05], "判定 3：換算が δ に比例しない（2 割以上ずれる）発電所": [s for s in R if bent[s]], "判定 3：平均曲線からの値と 2 割以上違う発電所": [s for s in R if far[s]],
            "判定 3 は": "決められない（回帰の段の影響）" if any(bent.values()) or any(far.values()) else "回帰の段の影響は、決めた幅の中"}


def judge(R):
    w = lambda s, x, k: R[s]["警報の数（行＝読みの動き δ・列＝低下 k）"][x][k]
    j1 = {s: bool(2 * w(s, "+1%", "0%") >= R[s]["組"]) for s in R}
    j2 = {s: bool(5 * w(s, "-1%", "3%") >= 4 * R[s]["組"]) for s in R}
    j3 = {s: bool(R[s]["_換算の丸め前%"]["+1%"] >= 50 * HEAVY) for s in R}
    return {"1. 低下が無くても、読みが 1% 高くなるだけで、半分以上の組が警報になる発電所が 2 か所以上": bool(sum(j1.values()) >= 2),
            "2. 読みが 1% 低くなっても、3% の低下が、Pen と Kel の両方で 8 割以上の組で警報のまま": bool(j2["Penmanshiel"] and j2["Kelmarsh"]),
            "3. 読みの 1% が、3 か所とも、重い侵食（3.7%）の半分以上の低下と同じ大きさに見える": bool(all(j3.values())), "_発電所ごと（1・2・3）": {s: [j1[s], j2[s], j3[s]] for s in R}}


def main():
    wf, raw, out = sys.argv[1:4]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    S22 = json.load(open(os.path.join(raw, "段階22", "まとめ.json"), encoding="utf-8"))
    S56 = json.load(open(os.path.join(raw, "段階56", "まとめ.json"), encoding="utf-8"))["発電所"]
    os.makedirs(out)
    R, sub = {}, {}
    for site in C.SITES:
        end, J = f"{int(str(np.datetime64(A.SPAN[site][1], 'M') - 1)[:4]) + 1}-01", plan(site)
        print(site, len(J), "回の当てはめ", flush=True)
        with get_context("spawn").Pool(workers, init, (wf, site, os.path.join(raw, FOLDER[site]), end)) as pool:
            d = pd.DataFrame(pool.map(one, J, chunksize=4))
        short = C.SHORT[site]
        d.to_csv(os.path.join(out, short + ".csv"), index=False)
        n = same_as_22(d, pd.read_csv(os.path.join(raw, "段階22", short + ".csv")))
        # 段階 22・56 の組と同じ風車だけ（気象の側にも値のある風車）を残す
        m = pd.read_csv(os.path.join(raw, "段階19", short + "_年.csv"))
        m = m[(m["物差し"] == C.B.MAIN) & (m["名前"] == "g1") & m["見込み"].notna()].set_index(KEY).index
        d = d[d["実際"].notna() & d.set_index(KEY).index.isin(m)].reset_index(drop=True)
        R[site] = {**table(d), "照合：段階 22 と同じ行の数": n}
        a, b = S22[site]["g1"]["自分"], S56[site]["段階 22 の組"]["g1"]["定格より下だけ"]["自分"]
        got = R[site]["警報の数（行＝読みの動き δ・列＝低下 k）"]["+0%"]
        if [R[site]["組"], R[site]["S%"], got["0%"]] != [a["件"], a["S%"], a["警報の数：低下なし"]] or [got[f"{k}%"] for k in (1, 2, 3)] != [b[f"警報の数：{k}%"] for k in (1, 2, 3)]:
            sys.exit(f"止める：{site} の δ＝0 の数が段階 22・56 と違う")
        if site == "HillOfTowie":
            sub["Hill の、2018-04 の変化をまたがない 8 組だけ（閾値もその組から）"] = table(d[~d["b"].map(crossing)])
            sub["Hill の、またぐ 7 組だけ（低下なし・閾値は 15 組から）"] = crossed(d)
    J = {**judge(R), "添える言い方": reading(R)}
    with open(os.path.join(out, "まとめ.json"), "x", encoding="utf-8") as fh:
        json.dump({"発電所": R, "補助": sub, "判定": J}, fh, ensure_ascii=False, indent=1)
    print(json.dumps(J, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
