"""段階 47：Penmanshiel の T08 の風速計の不具合（2021-11〜2022-05・運転者の記録あり）を、2 つの物差しがどう見たかを数える。
取り決め＝`結果/段階47_PenmanshielのT08の風速計の不具合を2つの物差しで_取り決め_2026-12-19.md`（数える前に指紋）。
新しい当てはめの計算はしない。段階 45・22・16 の保存した値を読んで、判定 1〜4 と記述を出す。
使い方：.venv/bin/python -I 実験/144_T08の風速計の不具合を2つの物差しで.py <出力の JSON（まだ無いもの）>
"""
import datetime as dt
import importlib.util
import json
import os
import statistics
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
P45 = os.path.join(R, "結果/生/段階43/Pen_沿うセンサー_2017-2023_位置.json")
P22 = os.path.join(R, "結果/生/段階22/Pen.csv")
P16C = os.path.join(R, "結果/生/段階16/Pen_確かめ.csv")
P16D = os.path.join(R, "結果/生/段階16/Pen_設計.csv")
P16S = os.path.join(R, "結果/生/段階16/まとめ_一基.json")
TARGET = "T08"
D_LIM = 0.08          # 2÷1−1 のずれの線
MIN_ROWS = 100        # 週の行の下限
F_MIN_WEEKS = 8       # F の長さの下限（当たった週の数）
J4_MIN_WEEKS = 4      # 判定 4 の連なりの長さ（当たった週の数）
OVERLAP_DAYS = 90     # 判定 1 の重なり
SHARE = 0.5           # 判定 2 の重なりの割合
E_LIM = -0.05         # 判定 1・3 の線
WS = (3, 6)


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def day(s):
    return dt.date.fromisoformat(str(s)[:10])


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    return dt.date(d.year + y, m + 1, 1)


def month_window(start, months):
    """[始まり, 次の始まりの前日]（両端を含む）"""
    s = day(str(start)[:7] + "-01")
    return s, add_months(s, months) - dt.timedelta(days=1)


def overlap_days(a, b):
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return max(0, (hi - lo).days + 1)


def weekly_d(W45):
    """風車ごとに {週: d}。d＝その風車の 2÷1−1 −（その週の行 100 以上のほかの風車の中央値）。行 100 未満の週は入れない"""
    ok = {t: {w: x["2÷1−1"] for w, x in W45[t]["週ごと"].items() if x["行"] >= MIN_ROWS and x["2÷1−1"] is not None and np.isfinite(x["2÷1−1"])} for t in W45}
    out = {}
    for t in ok:
        out[t] = {}
        for w, v in ok[t].items():
            o = [ok[u][w] for u in ok if u != t and w in ok[u]]
            if len(o) >= 3:
                out[t][w] = v - statistics.median(o)
    return out


def runs(dw, sign, lim=D_LIM):
    """sign＝+1（d > lim）・−1（d < −lim）・0（|d| > lim。判定 4 はこれ＝取り決めの |d|。Codex round-47 の推奨で直した）。当たった週の連なり。間の『値の無い週』は 1 週まで飛ばしてつなぐ。外れた週（値があって線の内側）があれば切る。
    返り値：[(最初の週, 最後の週, 当たった週の数)]"""
    if not dw:
        return []
    weeks = sorted(dw)
    first, last = day(weeks[0]), day(weeks[-1])
    cal = []
    w = first
    while w <= last:
        cal.append(w.isoformat())
        w += dt.timedelta(days=7)
    out, cur, gap = [], None, 0
    for w in cal:
        if w in dw:
            hit = dw[w] > lim if sign > 0 else (dw[w] < -lim if sign < 0 else abs(dw[w]) > lim)
            if hit:
                if cur is None:
                    cur = [w, w, 1]
                else:
                    cur[1], cur[2] = w, cur[2] + 1
                gap = 0
            else:
                if cur:
                    out.append(tuple(cur))
                cur, gap = None, 0
        else:
            if cur is not None:
                gap += 1
                if gap > 1:
                    out.append(tuple(cur))
                    cur, gap = None, 0
    if cur:
        out.append(tuple(cur))
    return out


def fault_period(dw_target):
    r = runs(dw_target, +1)
    if not r:
        raise RuntimeError("F が決まらない（d > 0.08 の週が無い）")
    best = max(r, key=lambda x: (x[2], x[0]))
    if best[2] < F_MIN_WEEKS:
        raise RuntimeError(f"F が短い（{best[2]} 週 < {F_MIN_WEEKS}）")
    if sum(1 for x in r if x[2] == best[2]) > 1:
        raise RuntimeError("一番長い連なりが 2 つあり、F が 1 つに決まらない")
    return (day(best[0]), day(best[1]) + dt.timedelta(days=6)), best, r


def own_ruler(d22, F):
    g = d22[(d22["物差し"] == "自分") & (d22["名前"] == "g1")].copy()
    g["e"] = g["実際"] / g["見込み"] - 1
    rows, j1, base_rows = [], [], []
    for (b, a), h in g.groupby(["b", "a"]):
        h = h.set_index("turbine")["e"]
        oa, ob = overlap_days(month_window(a, 12), F), overlap_days(month_window(b, 12), F)
        e8 = float(h[TARGET])
        others = h.drop(TARGET)
        rank = int((h < e8).sum()) + 1          # 1＝一番低い
        r = {"b": b, "a": a, "後の窓とFの重なり日": oa, "基準とFの重なり日": ob, "T08のe": e8, "順位（低い方から）": rank,
             "ほかの中央値": float(others.median()), "ほかの最小": float(others.min()), "ほかの最大": float(others.max())}
        rows.append(r)
        if oa >= OVERLAP_DAYS:
            j1.append(r)
        elif ob >= OVERLAP_DAYS and oa == 0:          # 取り決め：後の窓は F と重ならない（Codex round-47 の軽微で直した）
            base_rows.append(r)
    big = [(t, b, a, float(v)) for (b, a), h in g.groupby(["b", "a"]) for t, v in h.set_index("turbine")["e"].items() if v <= E_LIM]
    j1keys = {(r["b"], r["a"]) for r in j1}
    other_big = [x for x in big if not (x[0] == TARGET and (x[1], x[2]) in j1keys)]
    return rows, j1, base_rows, other_big


def neighbor_thresholds(m70, m69, d16d, names):
    de = d16d[(d16d["k"] == 0) & d16d["W"].isin(WS)]
    half = m70.half_of("Penmanshiel")
    return {W: m70.thresholds(g, names, half) for W, g in de.groupby("W")}


def neighbor_ruler(d16c, thr, F):
    c = d16c[(d16c["k"] == 0) & d16c["W"].isin(WS) & (d16c["turbine"] == TARGET)]
    out = []
    for _, r in c.iterrows():
        W = int(r["W"])
        win = month_window(r["cut"], W)
        share = overlap_days(win, F) / ((win[1] - win[0]).days + 1)
        lim = float(thr[W]["風車ごと"][0][TARGET])
        e = float(r["e"]) if pd.notna(r["e"]) else None
        out.append({"cut": r["cut"], "W": W, "Fに入る割合": round(share, 3), "T08のe": e, "閾値（低い側）": lim,
                    "警報": (e is not None and e < -lim), "判定に使う": share >= SHARE})
    return out


def menezes(d16d, thr, names):
    de = d16d[(d16d["k"] == 0) & (d16d["W"] == 6)]
    de = de[(de["cut"] >= "2020-01") & (de["cut"] <= "2021-01")]
    out = []
    for cut, h in de.groupby("cut"):
        h = h.set_index("turbine")["e"]
        for t in ("T02", "T08"):
            v = h.get(t)
            lim = float(thr[6]["風車ごと"][0][t])
            out.append({"cut": cut, "turbine": t, "e": None if v is None or pd.isna(v) else float(v), "順位（低い方から）": int((h < v).sum()) + 1 if v is not None and pd.notna(v) else None,
                        "閾値（低い側）": lim, "警報": bool(v is not None and pd.notna(v) and v < -lim)})
    return out


def check(d22, d16c, d16d, thr, S16):
    g = d22[(d22["物差し"] == "自分") & (d22["名前"] == "g1")]
    if g.groupby(["b", "a"]).size().shape[0] != 15 or set(g.groupby(["b", "a"]).size()) != {14}:
        raise RuntimeError("段階 22 の g1 が 15 窓 × 14 基になっていない")
    e = g["実際"] / g["見込み"] - 1
    if not np.isfinite(e).all():
        raise RuntimeError("段階 22 の e に有限でない値がある")
    for d, nm in ((d16c, "確かめ"), (d16d, "設計")):
        h = d[(d["k"] == 0) & d["W"].isin(WS)]
        if h["turbine"].nunique() != 14:
            raise RuntimeError(f"段階 16 の{nm}が 14 基そろわない")
    for W in WS:
        v = thr[W]["風車ごと"][0]
        got = [round(float(v.median()) * 100, 2), round(float(v.min()) * 100, 2), round(float(v.max()) * 100, 2)]
        want = S16["Penmanshiel"]["閾値%（低い側）"][f"W{W}_風車ごと"]
        if got != [want["中央値"], want["最小"], want["最大"]]:
            raise RuntimeError(f"作り直した閾値が段階 16 と合わない W{W}：{got} と {want}")


def without_f(dw_target, target_run):
    """T08 の週ごとの d から、F の連なりの週（最初の週〜最後の週）を抜く。
    【直し 2026-12-19・Codex round-48 の重大】前は F を含む |d| の連なりを丸ごと除き、F の直後に続く F の外の異常まで落としていた。
    F の週を抜いてから連なりを作れば、F の前後に残る部分だけが数えられる（F は 8 週以上なので、抜いた所で連なりは必ず切れる）"""
    a, b = target_run[0], target_run[1]
    return {w: v for w, v in dw_target.items() if not (a <= w <= b)}


def judge(j1, other_big, nb, all_runs, target_run=None):
    """all_runs＝{風車: {"abs": [...], "+": [...], "-": [...]}}。判定 4 は "abs"（|d| > 0.08）の連なりだけで数える。
    T08 の "abs" は、F の週を抜いた d（`without_f`）から作っておく（ここでは何も除かない）"""
    J1 = bool(j1) and all(r["T08のe"] <= E_LIM and r["順位（低い方から）"] == 1 for r in j1)
    used = [r for r in nb if r["判定に使う"]]
    J2 = None if (not used or any(r["T08のe"] is None for r in used)) else all(not r["警報"] for r in used)
    J3 = len(other_big) == 0
    extra = [(t, "abs", r) for t, rr in all_runs.items() for r in rr.get("abs", []) if r[2] >= J4_MIN_WEEKS]
    J4 = len(extra) == 0
    return {"判定1": J1, "判定2": J2, "判定3": J3, "判定4": J4, "判定2に使った窓の数": len(used), "判定1に使った窓の数": len(j1), "判定4のほかの連なり": extra}


def main():
    out = sys.argv[1]
    if os.path.exists(out):
        raise SystemExit("出力が既にある（上書きしない）")
    W45 = json.load(open(P45, encoding="utf-8"))
    d22 = pd.read_csv(P22)
    d16c, d16d = pd.read_csv(P16C), pd.read_csv(P16D)
    S16 = json.load(open(P16S, encoding="utf-8"))
    m70 = load("m70", "70_二つの発電所の集計.py")
    names = list(m70.M69.SITES["Penmanshiel"]["T"])
    thr = neighbor_thresholds(m70, m70.M69, d16d, names)
    check(d22, d16c, d16d, thr, S16)
    dw = weekly_d(W45)
    F, frun, allr = fault_period(dw[TARGET])
    all_runs = {t: {"abs": runs(without_f(dw[t], frun) if t == TARGET else dw[t], 0), "+": runs(dw[t], +1), "-": runs(dw[t], -1)} for t in dw}
    rows, j1, base_rows, other_big = own_ruler(d22, F)
    nb = neighbor_ruler(d16c, thr, F)
    J = judge(j1, other_big, nb, all_runs, frun)
    res = {"F": [F[0].isoformat(), F[1].isoformat()], "Fの連なり（最初の週・最後の週・当たった週）": frun, "T08の d > 0.08 の連なり全部": allr,
           "判定": J, "自分の風速計（g1 全部の窓）": rows, "判定1の窓": j1, "基準がFと重なる窓（記述）": base_rows,
           "e ≤ −5% のほかの（風車・窓）": other_big, "ほかの風車と比べる（T08・W3・W6）": nb, "Menezes の確かめ（W6・2020-01〜2021-01）": menezes(d16d, thr, names),
           "4週以上の連なり（全部の風車）": {t: {s: [r for r in v if r[2] >= J4_MIN_WEEKS] for s, v in rr.items()} for t, rr in all_runs.items()}}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "x", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({"F": res["F"], "判定": J}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
