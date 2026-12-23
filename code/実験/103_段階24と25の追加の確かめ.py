"""段階 24・25 の追加の確かめ（Codex 段階 24・25 の推奨 1〜3・軽微 2 を受けて。結果を見た後で、判定には使わない）。
使い方（.venv/bin/python -I 実験/103_段階24と25の追加の確かめ.py に続けて）：
  改修 <気象のフォルダ> <Hill の配列のフォルダ> <段階 24 の出力のフォルダ> <出力の JSON（まだ無いもの）>
    ① 見つけた境は動かさず、12 基の作業の期間を風車の間で入れ替えた時の当たりの数（同じ夏に集まっていることを入れた見積もり）
    ② 基準にした T13 は安定していたか：T13 の、自分の風速計から見込んだ出力のずれと、気象データから見込んだ風速計の読みのずれ（2021-10〜2022-06 で学び、翌年と 2 年後の同じ月で見る）
  学び直し <気象のフォルダ> <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）>
    ③ 出力に年 1% の低下を入れてから、見込みを学び直した 10 日ごとのずれ（101 の計算と同じ作り）
  まとめる <段階 25 の出力のフォルダ> <出力の JSON（まだ無いもの）>
    ③ の傾きと警報の数を、残差に後から掛けた時（101）と並べる。④ 段差が出た「窓 × 風車」の組の数（段差の総数と分ける）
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


M = load("m101", "101_段差を除いた傾き.py")
A, C, P, SITES = M.A, M.C, M.P, M.SITES
FILES, RATE, T13 = dict(zip(SITES, ("Hill", "Pen", "Kel"))), 0.01, 12


def swap(src, n=200000, seed=1):
    """①"""
    W = load("m99", "99_改修の時期を当てる.py")
    rows = json.load(open(os.path.join(src, "まとめ.json"), encoding="utf-8"))["A"]["風車ごと"]
    H = np.array([[W.hit(np.datetime64(rows[t]["境"][0]), np.datetime64(rows[t]["境"][1]), *rows[u]["作業"]) for u in W.SHORT] for t in W.SHORT])
    rg = np.random.default_rng(seed)
    k = np.array([H[np.arange(12), rg.permutation(12)].sum() for _ in range(n)])
    return {"当たりの期待する数": round(float(H.mean(1).sum()), 2), "12 基とも当たる割合": float(f"{(k == 12).mean():.2g}"), "10 基以上の割合": float(f"{(k >= 10).mean():.2g}"), "試した回数": n}


def steady(wf, folder):
    """②"""
    os.environ["OMP_NUM_THREADS"] = "6"
    E = load("m96", "96_段階22_事後の確かめ.py")
    E.init(wf, folder)
    g, X = E.C.G, E.G["X"]
    x = lambda t: np.column_stack([g["wind"][t, T13] * np.cbrt(g["common"][t, 0] / 1.225), g["common"][t, 1:]])
    tb = E.C.rows("2021-10", 9, T13)
    m = A.fit(x(tb), g["power"][tb, T13].astype(float))
    W = A.hourly(g["wind"][:, T13:T13 + 1].astype(float), g["ok"][:, T13:T13 + 1])[:, 0]
    hours = lambda t: (lambda h: h[np.isfinite(W[h])])(np.unique(t // 6))
    w = A.fit(X[hours(tb)], W[hours(tb)])
    out = {}
    for a in ("2022-10", "2023-10"):
        t = E.C.rows(a, 9, T13)
        h = hours(t)
        out[f"{a} から 9 か月"] = {"自分の風速計から見込んだ出力のずれ%": P(g["power"][t, T13].sum(dtype=float) / m.predict(x(t)).sum() - 1), "気象データから見込んだ読みのずれ%": P(W[h].sum() / w.predict(X[h]).sum() - 1)}
    return out


def init(wf, site, folder, end):
    """③ 窓ごとに低下の始まりが違うので、もとの出力を残しておく"""
    C.init(wf, site, folder, end)
    C.G["もと"] = C.G["power"]


def again(job):
    i, b = job
    G = C.G
    s = int((np.datetime64(b, "M").astype("datetime64[D]") - np.datetime64(f"{G['first']}-01-01", "D")).astype(int)) * M.DAY
    e = min(s + M.DAY * 1100, len(G["もと"]))
    q = G["もと"][:, i].astype(float)
    q[s:e] *= 1 - RATE * np.arange(e - s) / M.DAY / 365.25
    G["power"] = np.broadcast_to(q[:, None], G["もと"].shape)              # blocks は風車 i の列だけを読む
    out = M.blocks(job)
    G["power"] = G["もと"]
    return out


def merge(src):
    js, R = json.load(open(os.path.join(src, "まとめ.json"), encoding="utf-8")), {}
    for s in SITES:
        a, b = pd.read_csv(os.path.join(src, FILES[s] + ".csv")), pd.read_csv(os.path.join(src, FILES[s] + "_学び直し.csv"))
        z, late, real = (np.array([v[0] for v in M.farm(d, r, True)[0].values()]) for d, r in ((a, 0.0), (a, RATE), (b, 0.0)))
        S = M.rms(z)
        st = js[s]["段差の一覧"]
        R[s] = {"年 1% の警報（後から掛けた・学び直した・件）": [int((late < -1.645 * S).sum()), int((real < -1.645 * S).sum()), len(z)], "傾きの差の最大（年あたりポイント）": P(np.abs(late - real).max()), "学び直した時に傾きに出た割合%（中央値・最小）": [P(np.median((z - real) / RATE)), P(((z - real) / RATE).min())],
                "④ 段差の総数・段差が出た組・全部の組": [len(st), len({(x["窓"], x["風車"]) for x in st}), js[s]["見つかった段差の数（窓 × 風車のうち）"][1]]}
    return R


def save(R, out):
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


def main():
    what, *a = sys.argv[1:]
    out = a[-1]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    if what == "改修" and len(a) == 4:
        save({"① 作業の期間を 12 基の間で入れ替えた時": swap(a[2]), "② 基準にした T13 のずれ": steady(*a[:2])}, out)
    elif what == "学び直し" and len(a) == 4:
        wf, site, folder, _ = a
        end = f"{int(str(np.datetime64(A.SPAN[site][1], 'M') - 1)[:4]) + 1}-01"
        J = [(i, b) for b in M.windows(site) for i in range(len(A.M69.SITES[site]["T"]))]
        print(site, len(J), "個の並び", flush=True)
        with get_context("spawn").Pool(6, init, (wf, site, folder, end)) as pool:
            pd.DataFrame([r for x in pool.imap(again, J, chunksize=2) for r in x]).to_csv(out, index=False)
    elif what == "まとめる" and len(a) == 2:
        save(merge(a[0]), out)
    else:
        sys.exit("止める：使い方が違う")


if __name__ == "__main__":
    main()
