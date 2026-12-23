"""段階 22 の事後の確かめ（結果を見た後・判定には使わない）。実例で自分の風速計の物差しが逆向きに大きく動いた理由を、風速計の読みどうしの比べで調べる。
① T13 だけの改修（2021-09）：21 基のそれぞれについて、ほかの風車の風速計から見込んだ読みと、実際の読みの比（決める期間＝改修の前の 12 か月・比べる期間＝2021-10 から 6 か月）。T13 だけ動いていれば、読みの側が変わった
   回っている時（使う行）と、止まっている時（回転数 50 未満・使う行の外）を分ける。風速計の交換・設定の変更なら両方で動き、翼のまわりの流れの変化なら回っている時だけ動くはず
② 20 基の改修（2022-07〜2023-05）：1 基ずつ、T13（この間は変わっていない）の風速計と比べた読みの比（2021-10〜2022-02 対 2023-10〜2024-02）。同じ形を、変化の無い 2 組（2017-10 と 2019-10・2018-10 と 2020-10 から 5 か月ずつ）にも当てる
③ Hill の、変化の無いはずの期間（2016-01〜2021-08）に、発電所全体のずれがいつ動いたか（2016 年で決めた見込みに対する、四半期ごとの中央値）。気象データから見込んだ風速計の読みのずれも並べる
使い方：.venv/bin/python -I 実験/96_段階22_事後の確かめ.py <気象のフォルダ> <Hill の配列のフォルダ> <出力の JSON（まだ無いもの）>
"""
import importlib.util
import json
import os
import sys
from multiprocessing import get_context

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


C = load("m92", "92_自分の風速計を物差しにする.py")
A, P = C.A, C.P
LOW, HIGH, LEAST, T13 = 4.0, 14.0, 300, 12
G = {}


def init(wf, folder):
    os.environ["OMP_NUM_THREADS"] = "1"
    h = A.M69.suitei("HillOfTowie")
    D = h.load(folder, list(range(2016, 2025)))
    off = h.mask_works(np.ones_like(D["ok"]), A.M69.M63.M59.off_periods())
    d = h.farm_direction(D["yaw"], D["ok"])
    D["ok"] &= off
    X, _ = A.weather(wf, "HillOfTowie", 2016, 2024)
    C.put(h, 2016, D["wind"], D["power"], D["ok"], d, C.density(X["ERA5"][:, 6], X["ERA5"][:, 7]))
    still = off & (D["rpm"] < 50) & np.isfinite(D["wind"]) & (D["wind"] > 0)
    G.update(h=h, D=D, d=d, still=still, X=X["両方"])


def span(a, W):
    s = lambda m: G["h"].slot(m.astype("datetime64[D]"))
    a = np.datetime64(a, "M")
    return np.arange(s(a), s(a + W))


def reading(job):
    """風車 i の風速計の読みが、相手 refs の読みから見込んだ値の何倍か −1。回っている時と止まっている時"""
    i, refs, b, bW, a, W = job
    D = G["D"]

    def rows(t, mine):
        x = np.where(D["ok"][np.ix_(t, refs)], D["wind"][np.ix_(t, refs)], np.nan)
        good = mine[t, i] & (np.isfinite(x).sum(1) >= max(1, (len(refs) + 1) // 2)) & np.isfinite(G["d"][t])
        t, x = t[good], x[good]
        m = np.nanmedian(x, 1) if len(t) else np.zeros(0)
        keep = (m >= LOW) & (m <= HIGH)
        r = np.deg2rad(G["d"][t][keep])
        return np.column_stack([x[keep], m[keep], np.sin(r), np.cos(r)]), D["wind"][t[keep], i].astype(float)

    out = []
    for mine in (D["ok"], G["still"]):
        (x, y), (u, v) = rows(span(b, bW), mine), rows(span(a, W), mine)
        out.append((float(v.sum() / A.fit(x, y).predict(u).sum() - 1), len(v)) if min(len(y), len(v)) >= LEAST else (np.nan, len(v)))
    return i, out


def drift(i):
    """2016 年で決めた見込みに対する、四半期ごとの ①出力のずれ（自分の風速計から）②風速計の読みのずれ（気象データから・1 時間ごと）③出力のずれ（気象データから・1 時間ごと）"""
    tb = C.rows("2016-01", 12, i)
    x = lambda t: np.column_stack([C.G["wind"][t, i], C.G["common"][t]])
    m = A.fit(x(tb), C.G["power"][tb, i].astype(float))
    ok = C.G["ok"][:, i:i + 1]
    W, Y = (A.hourly(C.G[k][:, i:i + 1].astype(float), ok)[:, 0] for k in ("wind", "power"))
    hb = np.flatnonzero(np.isfinite(W[:8784]))
    w, p = A.fit(G["X"][hb], W[hb]), A.fit(G["X"][hb], Y[hb])
    out = []
    for q in range(4, 23):
        t = C.rows(str(np.datetime64("2016-01", "M") + 3 * q), 3 if q < 22 else 2, i)
        hs = np.unique(t // 6)
        hs = hs[np.isfinite(W[hs]) & np.isfinite(Y[hs])]
        r = lambda v, f: float(v.sum() / f.sum() - 1)
        out.append((r(C.G["power"][t, i], m.predict(x(t))), r(W[hs], w.predict(G["X"][hs])), r(Y[hs], p.predict(G["X"][hs]))) if len(t) > 1000 and len(hs) > 100 else (np.nan,) * 3)
    return out


def main():
    wf, folder, out = sys.argv[1:4]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    R, T = {}, A.M69.SITES["HillOfTowie"]["T"]
    with get_context("spawn").Pool(6, init, (wf, folder)) as pool:
        got = pool.map(reading, [(i, [j for j in range(21) if j != i], "2020-09", 12, "2021-10", 6) for i in range(21)])
        R["① T13 の改修の前後：風速計の読みの変化%（ほかの風車の風速計との比べ・行の数）"] = {name: {T[i]: [P(r[k][0]), r[k][1]] for i, r in got} for k, name in enumerate(("回っている時", "止まっている時"))}
        R["② T13 の風速計と比べた、20 基の読みの変化%（回っている時）"] = {}
        for name, b, a in (("改修の前 → 後（2021-10 → 2023-10 から 5 か月）", "2021-10", "2023-10"), ("変化なし（2017-10 → 2019-10）", "2017-10", "2019-10"), ("変化なし（2018-10 → 2020-10）", "2018-10", "2020-10")):
            e = {T[i]: r[0][0] for i, r in pool.map(reading, [(i, [T13], b, 5, a, 5) for i in range(21) if i != T13])}
            v = np.array([x for x in e.values() if np.isfinite(x)])
            R["② T13 の風速計と比べた、20 基の読みの変化%（回っている時）"][name] = {"中央値": P(np.median(v)), "最小": P(v.min()), "最大": P(v.max()), "プラスの数": [int((v > 0).sum()), len(v)], "風車ごと": {t: P(x) for t, x in e.items()}}
        d = np.array(pool.map(drift, range(21)))
    m = np.nanmedian(d, axis=0)
    R["③ 2016 年で決めた見込みに対するずれの中央値%（四半期ごと）"] = {str(np.datetime64("2016-01", "M") + 3 * q): {n: P(m[q - 4, k]) for k, n in enumerate(("出力（自分の風速計から）", "風速計の読み（気象から）", "出力（気象から）"))} for q in range(4, 23)}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False))


if __name__ == "__main__":
    main()
