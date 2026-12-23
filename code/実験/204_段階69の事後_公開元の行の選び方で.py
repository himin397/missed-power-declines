"""段階 69 の結果の後に足した確かめ（判定は変えない）：公開元の発表（WindEurope 2026・7 頁の表）の 3 つの組について、公開元と同じ行の選び方＝「設定表でずらす風向きの範囲の全部の行」（命令の大きさでも風速でも絞らない）にすると、こちらの差 D は公開元の値に近づくか。
行の選び方はこの 1 通りだけで、ほかの線は試していない。公開元との違いは残る：期間（公開元は 1〜4 月・こちらは 2026-02-04 から）・相手（公開元は T01・T13・T18 と地上のライダーを 1 つずつ・こちらは 7 基の回帰と、T01・T13・T18 の回帰）・風向きの作り方・使える行の条件・差の出し方（公開元は出力曲線から）
使い方：.venv/bin/python -I 実験/204_段階69の事後_公開元の行の選び方で.py <本番_行.csv> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m200", os.path.join(HERE, "200_入り切りの試験で見えるか.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
RES = {("T11", "T14"): (228, 255, -.4, 2.6), ("T03", "T07"): (192, 224, 0.0, 4.5), ("T02", "T05"): (211, 241, -.2, 1.9)}      # 発表の 7 頁の表：風向きの範囲・ずらす側 %・助けられる側 %

q = pd.read_csv(sys.argv[1], float_precision="round_trip", keep_default_na=False, na_values=[""], dtype={"時": str, **{f"助け_{t}": str for t in Z.T}})
F, u = Z.flips(int(q["続き"].max()) // 2 + 1), Z.usable(q)
out = {}
for (a, b), (lo, hi, ra, rb) in RES.items():
    x = u[(u["風向き"] >= lo) & (u["風向き"] < hi + 1) & (u[f"同じ_{a}"] == 1)]
    for t, sign, res in ((a, -1, ra), (b, 1, rb)):
        v = x[x["風車"] == t]
        few = v[v["見込み3"] >= Z.LEAST].assign(見込み=lambda w: w["見込み3"])
        out[f"{a}→{b}・{t}"] = {"公開元 %": res, "7 基の見込み": {**Z.test(v, F, sign), "95% の幅 %（日の引き直し）": Z.width(v)}, "3 基の見込み": {**Z.test(few, F, sign), "95% の幅 %（日の引き直し）": Z.width(few)},
                                 "命令 5 度以上の行の割合（入と切）": float((v[f"命令_{a}"].abs() >= Z.LIMIT).mean()), "命令の大きさの平均（度）": float(v[f"命令_{a}"].abs().mean())}
with open(sys.argv[2], "x", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1, allow_nan=False)
for k, v in out.items():
    g = lambda w: f"{w['D %']:+.1f}%（{w['95% の幅 %（日の引き直し）'][0]:+.1f}〜{w['95% の幅 %（日の引き直し）'][1]:+.1f}・p {w['片側 p']:.3f}・{w['行（入・切）']}）"
    print(k, f"公開元 {v['公開元 %']:+.1f}%", "7 基", g(v["7 基の見込み"]), "3 基", g(v["3 基の見込み"]), f"命令 5 度以上 {100 * v['命令 5 度以上の行の割合（入と切）']:.0f}%・平均 {v['命令の大きさの平均（度）']:.1f} 度")
