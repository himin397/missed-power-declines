"""段階 79 の下見：付ける前（印 0）の行と、作り物の組だけで、見込みの作り方を比べ、見分けられる大きさを出す。
渦発生器の組の印 1 の行は、読んだ直後に、時刻と印のほかを捨てる（load の守り。試験 test_243）。
使い方：.venv/bin/python -I 実験/243_….py <zip> <出力の JSON>"""
import io
import json
import os
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor

os.environ["OMP_NUM_THREADS"] = "1"                              # 並列は組ごと。1 つの回帰が全部のコアを取り合わないように
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

VG, PITCH = "Turbine Upgrade Dataset(VG Pair).csv", "Turbine Upgrade Dataset(Pitch Angle Pair).csv"
INPUTS = {"対照と風向き": ["c", "sin", "cos"], "対照と気象塔": ["c", "sin", "cos", "V", "rho", "S", "I"], "気象塔だけ": ["sin", "cos", "V", "rho", "S", "I"]}
WINDOW, FOLD, FOLDS, GAP = 56, 5, 10, 7


def load(path, name, open_after=False):
    """1 組を読む → 時刻順の表（t・印・V・D・rho・S・I・y・c・日の番号）。open_after が偽なら、印 1 の行の値を NaN にする"""
    with zipfile.ZipFile(path) as z:
        d = pd.read_csv(io.BytesIO(z.read(name)))
    d.columns = [c.replace(" ", "") for c in d.columns]
    d = d.rename(columns={"upgradestatus": "after", "y_test(normalized)": "y", "y_ctrl(normalized)": "c"})
    d["t"] = pd.to_datetime(d.pop("time"), format="%m/%d/%Y %H:%M")
    d = d[["t", "after", "V", "D", "rho", "S", "I", "y", "c"]].copy()
    if not open_after:
        d.loc[d["after"] == 1, ["V", "D", "rho", "S", "I", "y", "c"]] = np.nan
    if d["t"].duplicated().any() or not d["t"].is_monotonic_increasing:
        raise SystemExit("止める：時刻の重なりか、順番の乱れ")
    d["day"] = (d["t"].dt.normalize() - d["t"].dt.normalize().iloc[0]).dt.days
    v = d.drop(columns=["t", "after", "day"])
    d["sin"], d["cos"] = np.sin(np.deg2rad(d["D"])), np.cos(np.deg2rad(d["D"]))
    v = list(v) + ["sin", "cos"]
    d[v] = d[v].round(6)                                             # 最後の桁の違いで回帰の木が変わらないように
    return d.reset_index(drop=True)


def model():
    return HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0)


def expect(d, learn, look, cols):
    """learn の行で学び、look の行の見込みを返す"""
    return model().fit(d.loc[learn, cols].to_numpy(), d.loc[learn, "y"].to_numpy()).predict(d.loc[look, cols].to_numpy())


def crossed(d, rows, cols):
    """rows（真偽）の中で、5 日のまとまりを 10 に分け、自分のまとまりを学ばずに見込む"""
    f = np.full(len(d), np.nan)
    g = (d["day"].to_numpy() // FOLD) % FOLDS
    for k in range(FOLDS):
        look = rows & (g == k)
        if look.any():
            f[look] = expect(d, rows & (g != k), look, cols)
    return f


def change(d, before, after, cols):
    """（後の Σ実際 ÷ Σ見込み）÷（前の、自分を学ばない見込みでの同じ比）− 1。見込みは、前の行だけで学ぶ。日ごとの和も返す"""
    f = crossed(d, before, cols)
    f[after] = expect(d, before, after, cols)
    y = d["y"].to_numpy()
    r = lambda m: y[m].sum() / f[m].sum()
    s = pd.DataFrame({"day": d["day"], "y": y, "f": f, "after": after})[before | after].groupby(["after", "day"])[["y", "f"]].sum()
    return r(after) / r(before) - 1, s


def false_start(job):
    """付ける前の中に、56 日の偽の「後」を置く（前後 7 日は学ばない）→ 変化"""
    path, name, first, way, forward = job
    d = load(path, name)
    ok = (d["after"] == 0).to_numpy()
    day = d["day"].to_numpy()
    after = ok & (day >= first) & (day < first + WINDOW)
    before = ok & ((day < first - GAP) if forward else ((day < first - GAP) | (day >= first + WINDOW + GAP)))
    if after.sum() < 2500 or before.sum() < 8000:
        return None
    return {"組": name[24:-5], "始まり": int(first), "見込み": way, "前だけで学ぶ": forward, "後の行": int(after.sum()), "前の行": int(before.sum()), "変化": float(change(d, before, after, INPUTS[way])[0])}


def main(path, out):
    jobs = [(path, n, s, w, fw) for n, last in ((VG, 416), (PITCH, 213)) for s in range(0, last - WINDOW + 1, 14) for w in INPUTS for fw in (False, True) if not fw or s >= 150]
    with ProcessPoolExecutor(6) as ex:
        rows = [r for r in ex.map(false_start, jobs) if r]
    T = pd.DataFrame(rows)
    d = load(path, PITCH)
    e = {}
    whole = load(path, PITCH, open_after=True)
    a = (whole["after"] == 1).to_numpy()
    y = whole["y"].to_numpy()
    base = np.where((whole["V"] >= 9) & a, y / 1.05, y)
    e["本当の増え（1.05 を戻して出した）"] = float(y[a].sum() / base[a].sum() - 1)
    for w, c in INPUTS.items():
        e[w] = float(change(whole, ~a, a, c)[0])
    S = T.groupby(["組", "見込み", "前だけで学ぶ"])["変化"].agg(["count", "mean", "std", "min", "max"]).reset_index()
    json.dump({"偽の後": rows, "まとめ": S.to_dict("records"), "作り物の組": e}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print((S.assign(**{k: (100 * S[k]).round(2) for k in ("mean", "std", "min", "max")})).to_string())
    print({k: round(100 * v, 2) for k, v in e.items()})


if __name__ == "__main__":
    main(*sys.argv[1:])
