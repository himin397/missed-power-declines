"""段階 77 の数え直し：配布元のファイルから、`232`・`234`・`236`・道具箱を読み込まずに、別の書き方で、窓・外す行・見込み・ずれ・点数・割合・判定を作り直して照らす。
対象＝手順どおりの 6＋6（802 の風車×窓の全部）と、そこから出る判定・割合・窓ごとの数・警報の一覧。補助（外さない・12＋6・回帰なし）は、表から出る割合だけを作り直す（見込みのやり直しはしない）。
使い方：
  読む（uv run --no-project --isolated --with netCDF4 --with pandas --with pyarrow python -I 実験/237_段階77の数え直し.py 読む <データのフォルダ> <置き場（空）>）
  照らす（.venv/bin/python -I 実験/237_段階77の数え直し.py 照らす <置き場> <計算の CSV> <判定の JSON>）"""
import collections
import json
import math
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

CUT = 2.5112
PLAN = {"China": ["2020-01-01", "2020-04-01", "2020-07-01", "2020-10-01", "2021-01-01"], "Denmark": ["1992-03-01", "1992-06-01"], "BrazilS": ["2013-08-01"], "BrazilB": ["2013-08-01"]}
G = {}


def read(D, out):
    if os.listdir(out):
        raise SystemExit("止める：置き場が空でない")
    import netCDF4
    q = pd.read_parquet(f"{D}/SDWPF/sdwpf_2001_2112_full.parquet").sort_values(["Tmstamp", "TurbID"])
    T = sorted(q["TurbID"].unique())
    n = q.groupby("Tmstamp").size()
    if (n != len(T)).any():
        raise SystemExit("止める：中国の行が、時刻ごとに全部の風車分ない")
    grab = lambda c: q[c].to_numpy(float).reshape(len(n), len(T))
    pd.to_pickle({"t": pd.DatetimeIndex(n.index), "p": grab("Patv"), "v": grab("Wspd"), "y": grab("Ndir"), "d": None}, f"{out}/China.pkl")
    for name, f in (("Denmark", "Norrekaer/norre_m2_all.nc"), ("BrazilS", "Brazil/UEPS_v1.nc"), ("BrazilB", "Brazil/UEBB_v1.nc")):
        with netCDF4.Dataset(f"{D}/{f}") as z:
            z.set_auto_mask(True)
            g = lambda k: np.ma.masked_invalid(z.variables[k][:].astype(float)).filled(np.nan)
            if name == "Denmark":
                W = [a + str(b) for a in "abcdef" for b in range(1, 8) if f"{a}{b}_pow" in z.variables]
                x = {"t": pd.to_datetime("1991-12-22 23:36") + pd.to_timedelta(g("time"), unit="m"), "p": np.array([g(w + "_pow") for w in W]).T, "v": np.array([g(w + "_wsn") for w in W]).T, "d": g("d31_1")}
            else:
                x = {"t": pd.to_datetime(g("Time"), unit="s").round("min"), "p": g("active_power_total").T, "v": g("wind_speed_nacelle").T, "d": g("sonic_wind_direction")}
        pd.to_pickle({**x, "y": None}, f"{out}/{name}.pkl")
    print("読んだ")


def middle(y, on):
    """風車の向きの、円の上の中央値に近い値：平均の向きからの離れの中央値を足す（3 基以上）"""
    out = np.full(len(y), np.nan)
    for k in range(len(y)):
        a = y[k][on[k] & np.isfinite(y[k])]
        if len(a) >= 3:
            r = np.deg2rad(a)
            m = np.rad2deg(np.arctan2(np.sin(r).sum(), np.cos(r).sum()))
            out[k] = (m + np.median((a - m + 180) % 360 - 180)) % 360
    return out


def cutout(x, start):
    a = pd.Timestamp(start)
    b, c = a + pd.DateOffset(months=6), a + pd.DateOffset(months=12)
    k = np.asarray((x["t"] >= a) & (x["t"] < c))
    first = np.asarray(x["t"][k] < b)
    p, v = x["p"][k], x["v"][k]
    on = np.zeros(p.shape, bool)
    top = []
    for j in range(p.shape[1]):
        u = pd.DataFrame({"p": p[:, j], "v": v[:, j], "f": first})
        u["b"] = np.floor(u["v"].clip(0, 39))
        run = u[(u["p"] > 0) & u["v"].notna() & u["f"]]
        s = run.groupby("b")["p"].agg(["median", "count"])
        half = u["b"].map(s.loc[s["count"] >= 30, "median"] * .5).fillna(-np.inf)
        on[:, j] = ((u["p"] > 0) & u["v"].notna() & (u["p"] >= half)).to_numpy()
        w = u["p"][(u["p"] > 0) & u["f"]]
        if len(w) >= 400:
            top.append(np.percentile(w, 99.5))
    return {"p": p, "on": on, "first": first, "d": middle(x["y"][k], on) if x["y"] is not None else x["d"][k], "top": float(np.median(top))}


def one(z):
    from sklearn.ensemble import HistGradientBoostingRegressor
    name, start, i = z
    if G.get("k") != (name, start):
        G["c"], G["k"] = cutout(pd.read_pickle(f"{G['f']}/{name}.pkl"), start), (name, start)
    c = G["c"]
    o = [j for j in range(c["p"].shape[1]) if j != i]
    X = np.where(c["on"][:, o], c["p"][:, o], np.nan)
    use = c["on"][:, i] & (2 * np.isfinite(X).sum(1) >= len(o)) & np.isfinite(c["d"])
    a, b = use & c["first"], use & ~c["first"]
    if min(a.sum(), b.sum()) < 400:
        return name, start, i, int(b.sum()), np.nan, np.nan, np.nan, np.nan
    r = np.deg2rad(c["d"])
    Z = np.column_stack([X, np.sin(r), np.cos(r), np.where(np.isfinite(X).any(1), np.nanmedian(np.where(np.isfinite(X).any(1)[:, None], X, 0), 1), np.nan)])
    Z = Z[:, np.isfinite(Z[a]).any(0)]
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(Z[a], c["p"][a, i]).predict(Z[b]).sum()
    y = c["p"][b, i]
    if f <= 0:
        return name, start, i, int(b.sum()), np.nan, np.nan, np.nan, np.nan
    return (name, start, i, int(b.sum()), *(math.fsum(y - q * y * (y < .97 * c["top"])) / f - 1 for q in (0, .02, .03, .05)))


def init(f):
    os.environ["OMP_NUM_THREADS"] = "1"
    np.seterr(all="ignore")
    G["f"] = f


def points(W):
    """{(発電所, 始まり): {風車: (e0, e2, e3, e5)}} → {発電所: [[警報, 2, 3, 5%]…]}・窓ごとの m, s"""
    S, C = collections.defaultdict(list), {}
    for (n, x), v in W.items():
        v = {i: e for i, e in v.items() if e[0] == e[0]}
        if len(v) < 4:
            continue
        m = float(np.median([e[0] for e in v.values()]))
        s = 1.4826 * float(np.median([abs(e[0] - m) for e in v.values()]))
        C[n, x] = (m, s, len(v))
        for i, e in v.items():
            z = [(m - e[0]) / s]
            for q in e[1:]:                                              # 下げた後の自分を入れて、中央値とばらつきを作り直す
                w = [q] + [u[0] for j, u in v.items() if j != i]
                c = float(np.median(w))
                z.append((c - q) / (1.4826 * float(np.median([abs(u - c) for u in w]))))
            S[n].append((x, i, z))
    return S, C


def shares(S, line=CUT):
    R = {n: [len(v)] + [sum(z[k] > line for *_, z in v) / len(v) for k in range(4)] for n, v in S.items()}
    return R, [sum(r[k] for r in R.values()) / len(R) for k in range(1, 5)]


def check(folder, table, answer):
    q, J = pd.read_csv(table), json.load(open(answer, encoding="utf-8"))
    a = q[(q["学ぶ"] == 6) & (q["外し方"] == "手順")]
    old = {(r.発電所, r.始まり, int(r.風車)): (int(r.行), r.e0, r.e2, r.e3, r.e5) for r in a.itertuples()}
    jobs = [(n, x, i) for n, X in PLAN.items() for x in X for i in range(pd.read_pickle(f"{folder}/{n}.pkl")["p"].shape[1])]
    with get_context("spawn").Pool(6, init, (folder,)) as p:
        got = p.map(one, jobs, chunksize=3)
    new = {(n, x[:7], i): v for n, x, i, *v in got}
    bad = [f"組が違う {len(old)}・{len(new)}"] if set(old) != set(new) else []
    n = 0
    for k in sorted(set(old) & set(new)):
        for j, (u, v) in enumerate(zip(old[k], new[k])):
            n += 1
            if not (u == v or (u != u and v != v) or abs(u - v) <= 1e-9 * max(1, abs(v))):
                bad.append(f"{k} の {j} 番目：本体 {u}・数え直し {v}")
    W = collections.defaultdict(dict)
    for (f, x, i), v in new.items():
        W[f, x][i] = v[1:]
    S, C = points(W)
    R, M = shares(S)
    T = J["手順"]
    pair = [(R, T["発電所ごと［窓×風車・警報・2・3・5%］"], "発電所ごと"), (M, T["平均［警報・2・3・5%］"], "平均")]
    v = list(J["判定"].values())
    ok = set(S) == set(PLAN)
    pair += [([M[3] >= .50, M[0] <= .05] if ok else [None, None], v[:2], "判定"), ([.40 <= M[3] <= .60, .04 <= M[0] <= .07], v[2], "境目"),
             ([any(r[4] < .3 for r in R.values()), any(r[1] > .1 for r in R.values()), any(sum(e[0] != e[0] for e in w.values()) / len(w) > .1 for w in W.values())], v[3], "札")]
    pair.append((sorted((f, x, i) for f, V in S.items() for x, i, z in V if z[0] > CUT), sorted(tuple(r[:3]) for r in J["警報の出た風車（低下なし）"]), "警報の一覧"))
    key = next(k for k in J if k.startswith("窓ごと"))
    pair.append(({f"{f} {x}": [c, len(W[f, x]) - c, 100 * s, 100 * m, 100 * float(np.median([e[2] - e[0] for e in W[f, x].values() if e[0] == e[0]]))] for (f, x), (m, s, c) in C.items()}, {k: [r[0], r[1], r[5], r[6], r[7]] for k, r in J[key].items()}, "窓ごと"))
    for name, L, e in (("行を外さない", 6, "外さない"), ("12＋6 か月（中国だけ）", 12, "手順")):
        W2 = collections.defaultdict(dict)
        for r in q[(q["学ぶ"] == L) & (q["外し方"] == e)].itertuples():
            W2[r.発電所, r.始まり][int(r.風車)] = (r.e0, r.e2, r.e3, r.e5)
        pair.append((shares(points(W2)[0])[0], J["補助（判定は変えない）"][name]["発電所ごと［窓×風車・警報・2・3・5%］"], name))

    def flat(o, path=""):
        if isinstance(o, dict):
            return [y for k in sorted(o) for y in flat(o[k], f"{path}/{k}")]
        if isinstance(o, (list, tuple)):
            return [y for k, x in enumerate(o) for y in flat(x, f"{path}/{k}")]
        return [(path, o)]
    for x, y, name in pair:
        x, y = flat(x, name), flat(y, name)
        n += max(len(x), len(y))
        if len(x) != len(y):
            bad.append(f"{name}：数が違う {len(x)}・{len(y)}")
        bad += [f"{p}：数え直し {u}・本体 {w}" for (p, u), (r, w) in zip(x, y) if p != r or not (u == w or (not isinstance(u, str) and u is not None and w is not None and abs(u - w) <= 1e-9 * max(1, abs(w))))]
    print(f"照らした値 {n}・違い {len(bad)}")
    print("\n".join(bad[:40]))
    return int(bool(bad))


if __name__ == "__main__":
    if sys.argv[1] == "読む":
        read(*sys.argv[2:])
    else:
        sys.exit(check(*sys.argv[2:]))
