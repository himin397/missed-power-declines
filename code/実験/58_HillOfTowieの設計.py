"""段階 14-3：設定を決める。2016〜2018 年のデータだけを読み、変化の記録が無い期間で 8 通り（4 方式 × 2 範囲）の揺れを比べる。
比べる期間＝2017-01 から 2018-12 に収まる、各月始まりの 1・3・6・12 か月。決める期間は 1 年前（2016 年から）。
揺れの比べ方＝「検知 8 割になる発電量の低下」k80：
  閾値 thr＝e の低い側 5% 点の大きさ（誤報 5%）・k80＝（thr ＋ e の高い側 20% 点）÷ 感度の中央値。小さいほど良い。
使い方：.venv/bin/python -I 実験/58_HillOfTowieの設計.py <整理した配列のフォルダ> <出力 CSV（まだ無いもの）>
"""
import importlib.util
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("hs", os.path.join(HERE, "hot_suitei.py"))
H = importlib.util.module_from_spec(s)
s.loader.exec_module(H)
YEARS, LAST = range(2016, 2019), np.datetime64("2019-01", "M")
WS = (1, 3, 6, 12)
G = {}


def init(folder, years):
    os.environ["OMP_NUM_THREADS"] = "1"
    G["D"] = H.load(folder, years)
    G["dir"] = H.farm_direction(G["D"]["yaw"], G["D"]["ok"])


def one(job):
    """job＝（風車, 境の月, W, 方式, 範囲の名前）"""
    i, cut, W, m, b = job
    E, B, B12 = H.months(cut, W)
    r = H.estimate(G["D"], G["dir"], i, [j for j in range(21) if j != i], E, B12 if m == "回帰_直前12か月" else B, m, H.BAND if b == "手前" else None)
    return {"turbine": H.T[i], "cut": str(cut), "W": W, "method": m, "band": b, **r}


def jobs(first, last, methods=H.METHODS, bands=("全部", "手前"), ws=WS):
    """比べる期間が [first, last) に収まる境の月を全部"""
    out = []
    for W in ws:
        c = np.datetime64(first, "M")
        while c + W <= last:
            out += [(i, c, W, m, b) for i in range(21) for m in methods for b in bands]
            c += 1
    return out


def k80(e, sens):
    e = e[np.isfinite(e)]
    if len(e) < 20:
        return np.nan, np.nan
    thr = -np.quantile(e, 0.05)
    return thr, (thr + np.quantile(e, 0.80)) / np.nanmedian(sens)


def main():
    folder, out = sys.argv[1:3]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    J = jobs("2017-01", LAST)
    print(f"{len(J)} 通り", flush=True)
    with get_context("spawn").Pool(6, init, (folder, list(YEARS))) as pool:
        d = pd.DataFrame(pool.map(one, J, chunksize=8))
    d.to_csv(out, index=False)
    rows = []
    for (W, m, b), g in d.groupby(["W", "method", "band"], sort=False):
        thr, k = k80(g["e"].to_numpy(), g["sens"].to_numpy())
        rows.append({"W": W, "method": m, "band": b, "n": int(g["e"].notna().sum()), "欠け": int(g["e"].isna().sum()), "中央値": g["e"].median(),
                     "SD": g["e"].std(), "thr": thr, "感度": g["sens"].median(), "k80": k, "最大": g["e"].abs().max()})
    pd.set_option("display.width", 200, "display.max_rows", 100)
    R = pd.DataFrame(rows)
    print((R.assign(**{c: R[c] * 100 for c in ("中央値", "SD", "thr", "k80", "最大")})).round(2).to_string(index=False))
    print("\nk80 の平均（W＝3・6。%）")
    print((R[R["W"].isin([3, 6])].groupby(["method", "band"], sort=False)["k80"].mean() * 100).round(2).to_string())


if __name__ == "__main__":
    main()
