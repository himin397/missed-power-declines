"""段階 15-1（下見）：ピッチの角度だけを見て、TuneUp がいつ・どの風車に入っていたかを確かめる。**出力の良し悪しは計算しない**。
- 月 × 風車ごとに、ピッチの角度の中央値を、自分の回転数の帯（定格の手前）で出す。出力の大きさは使わない
- 9 基（変えた風車）と 12 基（変えていない風車）を、2023-06〜2024-02 の自分の値からの差で比べる
使い方：.venv/bin/python -I 実験/62_設定の変更の印.py <整理した配列のフォルダ> <出力の CSV（まだ無いもの）>
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
TUNED = ["T02", "T03", "T06", "T08", "T09", "T13", "T16", "T20", "T21"]
BANDS = {"低い回転": (600.0, 900.0), "中ほど": (900.0, 1200.0), "高い回転": (1200.0, 1500.0)}


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def main():
    folder, out = sys.argv[1:3]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    H = load("hs", "hot_suitei.py")
    D = H.load(folder, range(2016, 2026))
    month = D["time"].astype("datetime64[M]")
    print("回転数の分位（全基・運転中）：", np.nanpercentile(D["rpm"][D["ok"]], [1, 10, 25, 50, 75, 90, 99]).round(0))
    rows = []
    for m in np.arange(np.datetime64("2023-06"), np.datetime64("2026-01")):
        ix = np.flatnonzero(month == m)
        for i, t in enumerate(H.T):
            ok = D["ok"][ix, i]
            r, p = D["rpm"][ix, i][ok], D["pitch"][ix, i][ok]
            for b, (lo, hi) in BANDS.items():
                q = p[(r >= lo) & (r < hi) & np.isfinite(p)]
                rows.append({"month": str(m), "turbine": t, "band": b, "n": len(q), "pitch": float(np.median(q)) if len(q) >= 50 else np.nan})
    d = pd.DataFrame(rows)
    d.to_csv(out, index=False)
    pd.set_option("display.width", 240, "display.max_rows", 300, "display.max_columns", 40)
    for b in BANDS:
        x = d[d["band"] == b].pivot(index="month", columns="turbine", values="pitch")
        base = x.loc["2023-06":"2024-02"].median()
        z = (x - base).round(2)
        print(f"\n=== {b}：2023-06〜2024-02 の自分の中央値からの差（度）。基準の散らばり（月の SD の中央値）{x.loc['2023-06':'2024-02'].std().median():.3f}")
        print(pd.DataFrame({"変えた 9 基の中央値": z[TUNED].median(axis=1), "ほか 12 基の中央値": z[[t for t in H.T if t not in TUNED]].median(axis=1)}).T.to_string())
        print(z[TUNED + [t for t in H.T if t not in TUNED]].to_string())


if __name__ == "__main__":
    main()
