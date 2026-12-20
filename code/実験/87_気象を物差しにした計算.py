"""段階 19-2：公開の気象の再解析から、風車ごとの 1 時間の出力を見込み、発電所全体のずれ E＝（実際の合計 ÷ 見込みの合計）−1 を計算する。判定は `88`。
使い方（.venv/bin/python -I 実験/87_気象を物差しにした計算.py に続けて）：
  時刻 <気象のフォルダ> <発電所> <配列のフォルダ>                     … 出力と風速の相関を、−3〜+3 時間ずらして比べる（E は計算しない）
  年   <気象のフォルダ> <発電所> <配列のフォルダ> <出力の CSV>          … 基準の 12 か月 対 g 年後の 12 か月
  実例 <気象のフォルダ> <発電所> <配列のフォルダ> <出力の CSV>          … 12 か月 → 約 2 年後の 6〜2 月の 9 か月（Hill は後付けの前後も）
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


M83 = load("m83", "83_離れた年どうしの計算.py")
M69, SPAN = M83.M69, M83.SPAN
RULERS = ("両方", "ERA5", "MERRA2")
NEED, LEAST, YEAR, STEP = 5, 1000, 12, 3                             # 1 時間に要る行・学習と比べるのに要る時間の数
COMMON = (0.0, 0.01, 0.03)                                          # 確かめ：全部の風車に入れる低下
SAMPLES = {"HillOfTowie": ("2016-07", "2017-07", "2018-07"), "Penmanshiel": ("2018-07", "2019-07", "2020-07"), "Kelmarsh": ("2018-07", "2019-07", "2020-07", "2021-07")}      # 変化の無い時の、前の 12 か月の始まり
REAL = {"HillOfTowie": ("2021-07", "T13")}                            # 後付けの直前の 12 か月・除く風車
G = {}


def weather(folder, site, y0, y1):
    """年ごとの JSON → 1 時間ごとの入力（行＝y0-01-01 から続く 1 時間）"""
    get = lambda n, y: json.load(open(os.path.join(folder, f"{n}_{site}_{y}.json"), encoding="utf-8"))
    E, M = {k: [] for k in ("ws", "wd", "t", "p")}, {k: [] for k in ("ws", "wd")}
    for y in range(y0, y1 + 1):
        h = get("ERA5", y)["hourly"]
        for k, c in (("ws", "wind_speed_100m"), ("wd", "wind_direction_100m"), ("t", "temperature_2m"), ("p", "surface_pressure")):
            E[k] += h[c]
        m = get("MERRA2", y)["properties"]["parameter"]
        for k, c in (("ws", "WS50M"), ("wd", "WD50M")):
            M[k] += [m[c][s] for s in sorted(m[c])]
    e, m = ({k: np.array(v, float) for k, v in d.items()} for d in (E, M))
    if len({len(v) for v in (*e.values(), *m.values())}) != 1:
        raise RuntimeError("2 つの気象データの長さが違う")
    at = lambda v, k: np.concatenate([np.full(max(-k, 0), np.nan), v[max(k, 0):len(v) + min(k, 0)], np.full(max(k, 0), np.nan)])       # k 時間後の値
    turn = lambda d: [np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d))]
    X = {"ERA5": np.column_stack([*(at(e["ws"], k) for k in (-1, 0, 1, 2)), *turn(e["wd"]), e["t"], e["p"]]), "MERRA2": np.column_stack([*(at(m["ws"], k) for k in (-1, 0, 1)), *turn(m["wd"])])}
    X["両方"] = np.column_stack([X["ERA5"], X["MERRA2"]])
    return X, e["ws"]


def hourly(power, ok):
    """10 分値 → 1 時間の平均（使える行が NEED 行以上の時だけ。ほかは nan）"""
    n = len(ok) // 6
    p, k = power[:n * 6].reshape(n, 6, -1), ok[:n * 6].reshape(n, 6, -1)
    c = k.sum(1)
    with np.errstate(invalid="ignore"):
        return np.where(c >= NEED, np.where(k, p, 0.0).sum(1) / np.maximum(c, 1), np.nan)


def init(weather_folder, site, folder, end):
    os.environ["OMP_NUM_THREADS"] = "1"
    h = M69.suitei(site)
    if site == "HillOfTowie":
        D = h.load(folder, list(range(2016, int(end[:4]))))
        works = M69.M63.M59.off_periods()                               # 後付けの作業の期間は使わない（段階 14 と同じ）
        D["ok"] = h.mask_works(D["ok"], works)
    else:
        D = M69.read(h, site, folder, end)
    first = M69.SITES[site]["first"]
    X, ws = weather(weather_folder, site, first, int(end[:4]) - 1)
    Y = hourly(D["power"].astype(float), D["ok"])
    if len(Y) != len(ws):
        raise RuntimeError(f"出力と気象の長さが違う：{len(Y)}・{len(ws)}")
    G.update(h=h, X=X, Y=Y, ws=ws, first=first)


def span(a, W):
    """a の月の始まりから W か月の、時間の番号"""
    t0 = np.datetime64(f"{G['first']}-01-01T00", "h")
    a = np.datetime64(a, "M")
    f = lambda m: int((m.astype("datetime64[D]").astype("datetime64[h]") - t0) / np.timedelta64(1, "h"))
    return np.arange(f(a), f(a + W))


def fit(x, y):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0)
    return m.fit(x, y)


def one(job):
    """job＝（物差し, 風車, 前の期間の始まり, 長さ, [(名前, 後の期間の始まり, 長さ), …]）→ 後の期間ごとの、実際の合計・見込みの合計・時間の数"""
    ruler, i, b, bW, after = job
    y, x = G["Y"][:, i], G["X"][ruler]
    use = np.isfinite(y)
    B = span(b, bW)
    B = B[use[B]]
    m = fit(x[B], y[B]) if len(B) >= LEAST else None
    out = []
    for name, a, W in after:
        E = span(a, W)
        E = E[use[E]]
        r = {"物差し": ruler, "名前": name, "b": b, "a": a, "turbine": G["h"].T[i], "n_b": len(B), "n_e": len(E), "実際": np.nan, "見込み": np.nan, "当てはまり": np.nan}
        if m is not None and len(E) >= LEAST:
            f = m.predict(x[E])
            r.update(実際=float(y[E].sum()), 見込み=float(f.sum()), 当てはまり=float(np.corrcoef(f, y[E])[0, 1] ** 2))
            for k in COMMON[1:]:                                       # 物差しは外にあるので、全部の風車に入れた低下はそのまま出る（確かめ用）
                v = y[E]
                q = G["h"].change(v, -k, (float((G["h"].shape(v) * v).sum()), float(v.sum())))
                r[f"実際_{k:g}"] = float(q.sum())
        out.append(r)
    return out


def plan_years(site):
    a, z = (np.datetime64(v, "M") for v in SPAN[site])
    out, b = [], a
    while b + 2 * YEAR <= z:
        after = [(f"g{g}", str(b + YEAR * g), YEAR) for g in range(1, 20) if b + YEAR * (g + 1) <= z]
        out += [(r, i, str(b), YEAR, after) for r in RULERS for i in range(len(M69.SITES[site]["T"]))]
        b += STEP
    return out


def plan_case(site):
    """前の 12 か月（7 月〜6 月）→ 後の 9 か月（2 年後の 6 月〜2 月）"""
    out = []
    for kind, b, skip in [("変化なし", b, None) for b in SAMPLES[site]] + ([("後付けの後", *REAL[site])] if site in REAL else []):
        a = str(np.datetime64(b, "M") + 23)
        out += [(r, i, b, YEAR, [(kind, a, 9)]) for r in RULERS for i, t in enumerate(M69.SITES[site]["T"]) if t != skip]
    return out


def lag():
    """出力の平均と ERA5 の風速の順位の相関を、ずらしながら、夏と冬に分けて出す。風速の値 k＝時刻 t+k の値"""
    y = pd.DataFrame(G["Y"]).mean(axis=1).to_numpy()
    month = ((np.datetime64(f"{G['first']}-01-01T00", "h") + np.arange(len(y))).astype("datetime64[M]").astype(int) % 12) + 1
    out = {}
    for name, s in (("冬（11〜2 月）", np.isin(month, (11, 12, 1, 2))), ("夏（5〜8 月）", np.isin(month, (5, 6, 7, 8)))):
        out[name] = {k: round(float(pd.Series(y[s]).corr(pd.Series(np.roll(G["ws"], -k)[s]), method="spearman")), 4) for k in range(-3, 5)}
    return out


def main():
    what, wf, site, folder = sys.argv[1:5]
    end = f"{int(str(np.datetime64(SPAN[site][1], 'M') - 1)[:4]) + 1}-01"
    if what == "実例" and site in REAL:
        end = "2025-01"
    if what == "時刻":
        init(wf, site, folder, end)
        print(site, json.dumps(lag(), ensure_ascii=False))
        return
    out = sys.argv[5]
    if what not in ("年", "実例"):
        sys.exit("止める：使い方が違う")
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    J = plan_years(site) if what == "年" else plan_case(site)
    print(site, what, len(J), "回の当てはめ・配列は", end, "の前まで", flush=True)
    with get_context("spawn").Pool(6, init, (wf, site, folder, end)) as pool:
        d = pd.DataFrame([r for x in pool.imap(one, J, chunksize=4) for r in x])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["見込み"].isna().sum()))


if __name__ == "__main__":
    main()
