"""段階 19-3：`87` の出力から、①発電所全体のずれ E の、変化の無い年どうしの揺れと参考尺度（2.49 × S）②実例（Hill of Towie の後付け）が、変化の無い時の揺れと見分けられるか、を出す。当てはめの計算はしない。
使い方：.venv/bin/python -I 実験/88_気象を物差しにした判定.py <出力の JSON（まだ無いもの）> <発電所> <年 の CSV> <実例 の CSV> [<発電所> …（3 つずつ）]
"""
import json
import os
import sys

import numpy as np
import pandas as pd

TIMES, MAIN, GOAL = 1.645 + 0.842, "両方", 0.03                # 参考尺度 2.49 × S：ずれが「中心 0 の正規分布」なら、片側 5% の誤報で 8 割見つかる大きさ。確かめた検知率ではない（実際に入れた時の数は `93`）
P = lambda v: round(float(v) * 100, 2) if v is not None and np.isfinite(v) else None


def farm(d):
    """発電所全体のずれ：風車をまとめて、実際の合計 ÷ 見込みの合計 − 1。値の無い風車は、両方の合計から外す"""
    d = d[d["見込み"].notna()]
    g = d.groupby(["物差し", "名前", "b", "a"])
    s = g[["実際", "見込み", "実際_0.01", "実際_0.03"]].sum()
    out = pd.DataFrame({"E": s["実際"] / s["見込み"] - 1, "風車": g.size(), "当てはまり": g["当てはまり"].median()})
    for k in (.01, .03):
        out[f"見える割合_{k:g}"] = (s["実際"] - s[f"実際_{k:g}"]) / (s["実際"] * k)
    return out.reset_index()


def years(f):
    out = {}
    for (r, n), g in f.groupby(["物差し", "名前"], sort=False):
        k, s = int(n[1:]), float(np.sqrt((g["E"] ** 2).mean()))
        out.setdefault(r, {})[k] = {"件": len(g), "基準の始まりを 1 年ずつ離した組（独立ではない）": int(1 + (len(g) - 1) // 4), "S%": P(s), "平均%": P(g["E"].mean()), "最小%": P(g["E"].min()), "最大%": P(g["E"].max()),
                                    "参考尺度%（2.49 × S）": P(TIMES * s), "年あたり%": P(TIMES * s / k), "見込みと実際の相関係数の二乗（中央値）": round(float(g["当てはまり"].median()), 3)}
    return out


def rulers(f):
    """2 つの物差しの食い違い（同じ年どうしの、ERA5 だけの E − MERRA2 だけの E）"""
    w = f.pivot(index=["名前", "b"], columns="物差し", values="E")
    return {int(n[1:]): {"件": len(g), "食い違いの二乗平均の平方根%": P(np.sqrt(((g["ERA5"] - g["MERRA2"]) ** 2).mean())), "相関": round(float(g["ERA5"].corr(g["MERRA2"])), 2) if len(g) > 3 else None} for n, g in w.groupby(level="名前")}


def main():
    out, rest = sys.argv[1], sys.argv[2:]
    if not rest or len(rest) % 3:
        sys.exit("止める：使い方が違う")
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    R, cases = {}, []
    for site, a, b in zip(rest[::3], rest[1::3], rest[2::3]):
        f, c = farm(pd.read_csv(a)), farm(pd.read_csv(b))
        R[site] = {"年どうし": years(f), "物差しの食い違い": rulers(f), "全部の風車に入れた低下の見える割合%": {k: [P(f[k].min()), P(f[k].max())] for k in ("見える割合_0.01", "見える割合_0.03")}}
        cases.append(c.assign(発電所=site))
    c = pd.concat(cases, ignore_index=True)
    R["実例"] = {}
    for r, g in c.groupby("物差し", sort=False):
        base, real = g[g["名前"] == "変化なし"], g[g["名前"] == "後付けの後"]
        x = float(real["E"].iloc[0]) if len(real) == 1 else np.nan
        s = float(np.sqrt((base["E"] ** 2).mean()))
        R["実例"][r] = {"後付けの後の E%": P(x), "変化の無い時の E%": {f"{t['発電所']} {t['b']} から → {t['a']} から": P(t["E"]) for _, t in base.iterrows()}, "変化の無い組の数": len(base), "S%": P(s), "E ÷ S": round(x / s, 2) if s > 0 else None,
                        "①全部より大きい": bool(x > base["E"].max()), "②プラス": bool(x > 0), "変化の無い組のうち、E が後付けの後より大きい数": int((base["E"] >= x).sum())}
    S = {site: R[site]["年どうし"][MAIN] for site in rest[::3]}
    big = {site: {g: v["参考尺度%（2.49 × S）"] for g, v in t.items() if g <= 4} for site, t in S.items()}
    R["判定"] = {"2. 参考尺度%（g＝1〜4・主の物差し）": big, "3 か所とも、どの g でも 3% より小さい": bool(all(v < GOAL * 100 for t in big.values() for v in t.values())),
               "3. 実例が、変化の無い全部の組より大きく、プラス": bool(R["実例"][MAIN]["①全部より大きい"] and R["実例"][MAIN]["②プラス"])}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(R, fh, ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
