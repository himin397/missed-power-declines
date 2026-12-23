"""段階 77 の数え直し（`237`）で、中国だけ値が細かく違った理由の確かめ（指紋の後・結果を見た後）。本体と数え直しのコードは変えない。
1. 入力（出力・使う印・定格・風向き）のどこから違うか
2. 風向きだけを本体と同じ値にすると、ずれが完全に一致するか（中国の 670 の全部）
3. 数え直しの値のままで、割合と判定がどれだけ動くか
使い方：.venv/bin/python 実験/240_段階77の数え直しの違い.py <結果/生/段階77 のフォルダ> <数え直しの配列のフォルダ> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(n, p):
    s = importlib.util.spec_from_file_location(n, os.path.join(HERE, p))
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


M, K = load("m236", "236_新しい4か所に1回だけ当てる.py"), load("m237", "237_段階77の数え直し.py")
G = {}


def begin(W, Q):
    K.init(Q)
    G["W"] = W


def one(z):
    """数え直しの見込み。z[3]＝True なら、風向きだけ本体の値に替える"""
    n, x, i, swap = z
    if swap and K.G.get("s") != (n, x):
        c = K.cutout(pd.read_pickle(f"{K.G['f']}/{n}.pkl"), x)
        with np.load(os.path.join(G["W"], "配列", n + ".npz")) as f:
            c["d"] = M.window({k: f[k] for k in f.files}, x[:7], 6, 6)["d"]
        K.G.update(c=c, k=(n, x), s=(n, x))
    return K.one((n, x, i))


def main(W, Q, out):
    np.seterr(all="ignore")
    R, size = {"1. 入力の違い": {}}, {}
    for n, X in K.PLAN.items():
        with np.load(os.path.join(W, "配列", n + ".npz")) as f:
            z = {k: f[k] for k in f.files}
        y = pd.read_pickle(f"{Q}/{n}.pkl")
        size[n] = y["p"].shape[1]
        for x in X:
            a, b = M.window(z, x[:7], 6, 6), K.cutout(y, x)
            d = np.abs((a["d"] - b["d"] + 180) % 360 - 180)
            R["1. 入力の違い"][f"{n} {x[:7]}"] = {"出力": bool(np.array_equal(a["P"], b["p"], equal_nan=True)), "使う印": bool(np.array_equal(a["ok"], b["on"])), "定格": bool(a["rated"] == b["top"]), "風向きの違いの最大（度）": float(np.nanmax(d))}
    q = pd.read_csv(os.path.join(W, "ずれ.csv"))
    q = q[(q["学ぶ"] == 6) & (q["外し方"] == "手順")]
    jobs = lambda swap, names: [(n, x, i, swap) for n in names for x in K.PLAN[n] for i in range(size[n])]
    with get_context("spawn").Pool(6, begin, (W, Q)) as p:
        plain, same = p.map(one, jobs(False, K.PLAN), chunksize=3), None
    with get_context("spawn").Pool(6, begin, (W, Q)) as p:
        same = p.map(one, jobs(True, ["China"]), chunksize=3)
    cols = ["発電所", "始まり", "風車", "行", "e0", "e2", "e3", "e5"]
    for name, got in (("数え直しのまま", plain), ("風向きだけ本体と同じにした時（中国）", same)):
        g = pd.DataFrame(got, columns=cols).assign(始まり=lambda v: v["始まり"].str[:7]).merge(q[cols], on=cols[:3], suffixes=("", "_本体"), validate="one_to_one")
        d = pd.concat([(g[c] - g[c + "_本体"]).abs() for c in cols[4:]], axis=1).max(axis=1)
        R["2. " + name] = {s: {"風車×窓": len(v), "1e-9 より違う": int((d[v.index] > 1e-9).sum()), "違いの最大（ポイント）": 100 * float(d[v.index].max()), "行の数の違い": int((v["行"] != v["行_本体"]).sum())} for s, v in g.groupby("発電所")}
    m = M.marks(pd.DataFrame(plain, columns=cols).assign(始まり=lambda v: v["始まり"].str[:7], 学ぶ=6))
    m0 = M.marks(q)
    a = {(r.発電所, r.始まり, r.風車) for r in m[m["z0"] > M.LINE].itertuples()}
    b = {(r.発電所, r.始まり, r.風車) for r in m0[m0["z0"] > M.LINE].itertuples()}
    R["3. 数え直しの値で出した割合"], R["3b. 本体"] = M.table(m, M.LINE), M.table(m0, M.LINE)
    R["3c. 警報の一覧の違い"] = {"数え直しだけ": sorted(map(str, a - b)), "本体だけ": sorted(map(str, b - a))}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
