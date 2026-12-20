"""段階 14 の部品：1 基の出力が、周りの風車から見込まれる出力に比べて何 % ずれたかを推定する。
e＝（比べる期間の出力の合計 ÷ 見込みの合計）−1。見込みは、前の年の同じ月（か、直前の 12 か月）で決める。
"""
import os

import numpy as np

T = [f"T{k:02d}" for k in range(1, 22)]
T0 = np.datetime64("2016-01-01T00:00")
RATED = 2300.0
BAND = (100.0, 1700.0)                 # 「定格の手前だけ」の範囲（相手の出力の中央値 kW）
METHODS = ("比の合計", "風向きの表", "回帰_同じ月", "回帰_直前12か月")
MIN_ROWS = 400                          # 比べる期間・決める期間のどちらも、これより少なければ推定しない（約 2.8 日分）


def load(folder, years):
    """年ごとの npz をつなぐ。年は 2016 から続いていること"""
    if list(years) != list(range(2016, 2016 + len(years))):
        raise ValueError("年は 2016 から続けて渡す")
    z = [np.load(os.path.join(folder, f"{y}.npz")) for y in years]
    D = {k: np.concatenate([a[k] for a in z]) for k in ("power", "wind", "rpm", "yaw", "pitch", "ok")}
    D["time"] = T0 + np.arange(len(D["ok"])) * np.timedelta64(10, "m")
    return D


def mask_works(ok, works):
    """翼の改修の作業の最初の日から最後の日まで、その風車を使わない印にする。works＝{風車の番号: (最初の日, 最後の日)}"""
    ok = ok.copy()
    for i, (a, b) in works.items():
        ok[max(0, slot(a)):max(0, slot(np.datetime64(b, "D") + 1)), i] = False
    return ok


def slot(day):
    """日付（numpy の datetime64）→ 行の番号"""
    return int((np.datetime64(day, "m") - T0) / np.timedelta64(10, "m"))


def wrap(a):
    return (a + 180.0) % 360.0 - 180.0


def farm_direction(yaw, running):
    """発電所の風向き＝動いている風車の向きの、円の上の中央値に近い値（1 基の向きの狂いに引きずられにくい）"""
    y = np.where(running, yaw, np.nan)
    r = np.deg2rad(y)
    with np.errstate(invalid="ignore", divide="ignore"):
        s, c, n = np.nansum(np.sin(r), 1), np.nansum(np.cos(r), 1), np.isfinite(y).sum(1)
        base = np.rad2deg(np.arctan2(s, c))
        dev = wrap(y - base[:, None])
        dev[n == 0] = 0.0
        d = (base + np.nanmedian(dev, 1)) % 360.0
    return np.where(n >= 3, d, np.nan)


def shape(p):
    """変化の効き方の形：定格の手前では 1・定格に近づくと 0（RES の T13 の図の形に合わせた近似）"""
    return np.clip((RATED - p) / 400.0, 0.0, 1.0)


def change(p, k, total):
    """出力 p に、使った行の発電量の合計が k（例 −0.02）だけ変わるような変化を入れる。total＝使った行の（Σg·p, Σp）。
    停止・抑制・着氷の日などで外した行は含まないので、期間全体や年間の発電量の割合ではない"""
    gp, sp = total
    return p * (1.0 + k * sp / gp * shape(p))


def estimate(D, direction, i, refs, E, B, method, band, inject=0.0, seed=0):
    """i＝調べる風車・refs＝相手・E と B＝行の番号の並び（比べる期間・決める期間）。
    相手は、その時刻に半分以上が ok の行だけ使う。inject＝比べる期間に入れる人工の変化（使った行の発電量に対する割合）。
    並び（tuple）で渡すと、見込みを 1 回だけ決めて、変化ごとの結果の並びを返す。
    返り値：e・感度（使った行の発電量 1% の変化で e が何 % 動くか）・行の数・share（使った行の発電量が、その風車の期間全体の発電量に占める割合）"""
    def rows(ix):
        ref = np.where(D["ok"][np.ix_(ix, refs)], D["power"][np.ix_(ix, refs)], np.nan)
        good = D["ok"][ix, i] & (np.isfinite(ref).sum(1) >= max(1, (len(refs) + 1) // 2)) & np.isfinite(direction[ix])
        ix, ref = ix[good], ref[good]
        return ix, ref, np.nanmedian(ref, 1) if len(ix) else np.zeros(0)

    e_ix, e_ref, e_med = rows(E)
    b_ix, b_ref, b_med = rows(B)
    none = {"e": np.nan, "sens": np.nan, "n_e": len(e_ix), "n_b": len(b_ix), "share": np.nan}
    many = isinstance(inject, tuple)
    none = [none] * len(inject) if many else none
    if min(len(e_ix), len(b_ix)) < MIN_ROWS:
        return none
    p0, pb = D["power"][e_ix, i].astype(float), D["power"][b_ix, i].astype(float)
    tot = (float((shape(p0) * p0).sum()), float(p0.sum()))
    use_e = np.ones(len(e_ix), bool) if band is None else (e_med >= band[0]) & (e_med <= band[1])
    use_b = np.ones(len(b_ix), bool) if band is None else (b_med >= band[0]) & (b_med <= band[1])
    if min(use_e.sum(), use_b.sum()) < MIN_ROWS:
        return none
    if method == "比の合計":
        f = e_med * (pb[use_b].sum() / b_med[use_b].sum())
    elif method == "風向きの表":
        f = table(b_med[use_b], direction[b_ix][use_b], pb[use_b], e_med, direction[e_ix])
        use_e &= np.isfinite(f)
    else:
        from sklearn.ensemble import HistGradientBoostingRegressor
        fx = lambda ref, d: np.column_stack([ref, np.sin(np.deg2rad(d)), np.cos(np.deg2rad(d)), np.nanmedian(ref, 1)])
        m = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0,
                                          early_stopping=False, random_state=seed)
        m.fit(fx(b_ref[use_b], direction[b_ix][use_b]), pb[use_b])
        f = m.predict(fx(e_ref, direction[e_ix]))
    if use_e.sum() < MIN_ROWS or not f[use_e].sum() > 0 or not tot[0] > 0:
        return none
    g = shape(p0) * p0
    every = D["power"][E, i].astype(float)
    every = every[np.isfinite(every) & (every > 0)].sum()
    sens = (g[use_e].sum() / p0[use_e].sum()) / (tot[0] / tot[1])
    out = [{"e": float((change(p0, k, tot) if k else p0)[use_e].sum() / f[use_e].sum() - 1.0), "sens": float(sens), "n_e": int(use_e.sum()),
            "n_b": int(use_b.sum()), "share": float(p0[use_e].sum() / every)} for k in (inject if many else (inject,))]
    return out if many else out[0]


def table(sb, db, pb, se, de, step=100.0, sector=30.0, least=5):
    """相手の出力（100 kW ごと）× 風向き（30 度ごと）の平均の表。表の中は出力の向きに直線でつなぐ。5 行未満のます目は使わない"""
    ks, kd = np.floor(sb / step).astype(int), np.floor((db % 360.0) / sector).astype(int) % int(360 / sector)
    out = np.full(len(se), np.nan)
    ked = np.floor((de % 360.0) / sector).astype(int) % int(360 / sector)
    for d in range(int(360 / sector)):
        m, h = kd == d, ked == d
        if not m.any() or not h.any():
            continue
        x, y = [], []
        for k in np.unique(ks[m]):
            c = m & (ks == k)
            if c.sum() >= least:
                x.append(sb[c].mean())
                y.append(pb[c].mean())
        if len(x) >= 2:
            v = np.interp(se[h], x, y)
            v[(se[h] < x[0] - step) | (se[h] > x[-1] + step)] = np.nan
            out[h] = v
    return out


def months(cut, W):
    """比べる期間（cut から W か月）・前の年の同じ月・直前の 12 か月 の、行の番号"""
    c = np.datetime64(cut, "M")
    span = lambda a, b: np.arange(max(0, slot(a.astype("datetime64[D]"))), slot(b.astype("datetime64[D]")))
    return span(c, c + W), span(c - 12, c - 12 + W), span(c - 12, c)
