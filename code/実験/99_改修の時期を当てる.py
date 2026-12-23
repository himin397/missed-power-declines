"""段階 24：Hill of Towie の翼の改修の時期を、10 日ごとのずれの段差から当てられるか。
使い方：.venv/bin/python -I 実験/99_改修の時期を当てる.py <気象のフォルダ> <Hill の配列のフォルダ> <出力の JSON（まだ無いもの）> <10 日ごとの値の CSV（まだ無いもの）>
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
SHORT = ("T01", "T02", "T03", "T04", "T05", "T08", "T09", "T14", "T17", "T18", "T19", "T21")      # 作業が 7 週間以内に終わった 12 基
WINDOWS = {"改修": ("2021-10-01", "2023-07-01"), "変化なし": ("2018-10-01", "2020-07-01")}            # 終わりの日は含まない
BLOCK, FOLDS, LEAST, EDGE, SLACK = 10, 5, 200, 60, 15                     # まとまりの日数・分け方・要る行・両端で候補にしない日数・当たりの幅の余り（日）
DAY = 144
G = {}


def init(wf, folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    h = A.M69.suitei("HillOfTowie")
    D = h.load(folder, list(range(2016, 2024)))                           # 作業の期間を外す印は付けない（日付を教えることになる）
    X, _ = A.weather(wf, "HillOfTowie", 2016, 2023)
    d = h.farm_direction(D["yaw"], D["ok"])
    put(h, D, d, np.repeat(C.density(X["ERA5"][:, 6], X["ERA5"][:, 7]), 6))


def put(h, D, d, rho):
    r = np.deg2rad(d)
    G.update(h=h, D=D, turn=np.column_stack([np.sin(r), np.cos(r)]), rho=rho)


def inputs(kind, t, i):
    """(入力, 目標)。A＝自分の風速（空気の密度で直したもの）→出力・B＝ほかの風車の出力→出力・C＝ほかの風車の風速→風速。使えない行は落として、残した行の番号も返す"""
    D = G["D"]
    good = D["ok"][t, i] & np.isfinite(D["wind"][t, i]) & np.isfinite(G["turn"][t]).all(1)
    if kind == "A":
        t = t[good & np.isfinite(G["rho"][t])]
        # 密度をそのまま入力にすると、季節を通して日付が漏れ、段差が見込みに吸われる（作り物の試験で見つけた）
        return np.column_stack([D["wind"][t, i] * np.cbrt(G["rho"][t] / 1.225), G["turn"][t]]), D["power"][t, i].astype(float), t
    others = [j for j in range(D["ok"].shape[1]) if j != i]
    key = "power" if kind == "B" else "wind"
    x = np.where(D["ok"][np.ix_(t, others)], D[key][np.ix_(t, others)], np.nan)
    good &= np.isfinite(x).sum(1) >= (len(others) + 1) // 2
    t, x = t[good], x[good]
    return np.column_stack([x, np.nanmedian(x, 1), G["turn"][t]]), D[key][t, i].astype(float), t


def blocks(job):
    """10 日ごとの（実際の合計 ÷ 見込みの合計 −1）と行の数。見込みは、そのまとまりを含む 1/5 を除いて学んだもの"""
    kind, name, i = job
    s, e = (G["h"].slot(np.datetime64(v)) for v in WINDOWS[name])
    x, y, t = inputs(kind, np.arange(s, e), i)
    b = (t - s) // (DAY * BLOCK)
    n = -(-(e - s) // (DAY * BLOCK))
    f = np.full(len(t), np.nan)
    for k in range(FOLDS):
        out = b % FOLDS == k
        if out.any() and (~out).any():
            f[out] = A.fit(x[~out], y[~out]).predict(x[out])
    cnt = np.bincount(b, minlength=n)
    with np.errstate(invalid="ignore", divide="ignore"):
        E = np.bincount(b, y, n) / np.bincount(b, f, n) - 1
    return [{"信号": kind, "窓": name, "turbine": G["h"].T[i], "まとまり": k, "始まり": str(np.datetime64(WINDOWS[name][0]) + BLOCK * k), "n": int(cnt[k]), "E": E[k] if cnt[k] >= LEAST else np.nan} for k in range(n)]


def splits(E, start):
    """境の候補：（前の最後のまとまり, 後の最初のまとまり, 境の始まりの日, 終わりの日）。値の無いまとまりは飛ばす。両端 EDGE 日は候補にしない"""
    start, ix = np.datetime64(start), np.flatnonzero(np.isfinite(E))
    end = start + BLOCK * len(E)
    out = []
    for a, b in zip(ix[:-1], ix[1:]):
        u, v = start + BLOCK * int(a + 1), start + BLOCK * int(b)
        if u >= start + EDGE and v <= end - EDGE:
            out.append((a, b, u, v))
    return out


def best(E, n, start):
    """行の数で重みをつけて、1 か所で 2 つの平均に分けた時に、残りのばらつきが一番小さくなる境"""
    E, n, r = np.asarray(E, float), np.asarray(n, float), []
    for a, b, u, v in splits(E, start):
        ok = np.isfinite(E)
        left = ok & (np.arange(len(E)) <= a)
        right = ok & (np.arange(len(E)) >= b)
        m = [np.average(E[q], weights=n[q]) for q in (left, right)]
        r.append((sum((n[q] * (E[q] - k) ** 2).sum() for q, k in zip((left, right), m)), m[1] - m[0], u, v))
    return min(r, key=lambda q: q[0]) if r else None


def hit(u, v, first, last):
    return bool(v >= np.datetime64(first) - SLACK and u <= np.datetime64(last) + SLACK)


def luck(ps):
    """当たる確率が ps の、独立な試しで、当たりの数が k 以上になる確率（k＝0〜len）"""
    d = np.array([1.0])
    for p in ps:
        d = np.convolve(d, [1 - p, p])
    return d[::-1].cumsum()[::-1]


def judge(d, works):
    R = {}
    for kind, g in d.groupby("信号"):
        S = {}
        for (name, t), x in g.groupby(["窓", "turbine"]):
            x = x.sort_values("まとまり")
            S[name, t] = (best(x["E"], x["n"], x["始まり"].iloc[0]), splits(x["E"].to_numpy(), x["始まり"].iloc[0]))
        none = {t: abs(v[0][1]) for (name, t), v in S.items() if name == "変化なし" and v[0]}
        line = float(np.quantile(list(none.values()), .95))
        rows, ps = {}, []
        for t in sorted({t for name, t in S if name == "改修"}):
            s, cand = S["改修", t]
            if s is None:
                rows[t] = None
                continue
            a, b = works[t]
            rows[t] = {"作業": [a, b], "境": [str(s[2]), str(s[3])], "段差%": P(s[1]), "線を超えた": bool(abs(s[1]) > line), "当たり": hit(s[2], s[3], a, b)}
            if t in SHORT:
                ps.append(np.mean([hit(u, v, a, b) for _, _, u, v in cand]))
        m = [rows[t] for t in SHORT if rows.get(t)]
        k = sum(r["当たり"] for r in m)
        mid = lambda p: np.datetime64(p[0]) + (np.datetime64(p[1]) - np.datetime64(p[0])) // 2
        u, v = (pd.Series([mid(r[q]).astype("datetime64[D]").astype(int) for r in m]) for q in ("作業", "境"))
        R[kind] = {"1. 当たり（12 基）": [int(k), len(m)], "偶然だけなら（期待する数・これ以上当たる確率）": [round(float(np.sum(ps)), 2), float(f"{luck(ps)[k]:.2g}")], "2. 線を超えた・マイナスの向き（12 基）": [sum(r["線を超えた"] for r in m), sum(r["段差%"] < 0 for r in m)],
                   "大きさの線%（変化の無い窓の 95% 点）": P(line), "変化の無い窓の段差の中央値%（絶対値）": P(np.median(list(none.values()))), "段差の中央値%（12 基）": round(float(np.median([r["段差%"] for r in m])), 2), "3. T13（対照）": rows.get("T13"), "4. 作業の日と境の日の順位の相関（12 基）": round(float(u.corr(v, method="spearman")), 2) if min(u.nunique(), v.nunique()) > 1 else None, "風車ごと": rows}
    R["判定"] = {"時期を当てられた（A・9 基以上・偶然 1% より小さい）": bool(R["A"]["1. 当たり（12 基）"][0] >= 9 and R["A"]["偶然だけなら（期待する数・これ以上当たる確率）"][1] < .01)}
    return R


def main():
    wf, folder, out, table = sys.argv[1:5]
    if os.path.exists(out) or os.path.exists(table):
        sys.exit("止める：出力が既にある")
    J = [(k, w, i) for k in "ABC" for w in WINDOWS for i in range(21)]
    with get_context("spawn").Pool(6, init, (wf, folder)) as pool:
        d = pd.DataFrame([r for x in pool.imap(blocks, J, chunksize=2) for r in x])
    d.to_csv(table, index=False)
    h = A.M69.M63.M59
    R = judge(d, {h.H.T[i]: v for i, v in h.works().items()})
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
