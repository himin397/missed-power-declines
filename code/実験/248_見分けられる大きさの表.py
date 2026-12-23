"""段階 79：偽の境目（下見_2.json）の D に上がり k を足し、標準誤差は据え置いて、判定 1（と厳しい側）が「はい」になる割合を数える。
使い方：.venv/bin/python -I 実験/248_….py <下見_2.json> <出力.json>"""
import json
import sys

from scipy import stats

J = json.load(open(sys.argv[1], encoding="utf-8"))["偽の境目"]
UP, out = (0, .0113, .0132, .0148, .0168, .02, .025, .03, .035, .04), []
for way, group in (("対照と風向き", "VG Pair"), ("対照と気象塔", "VG Pair"), ("気象塔だけ（対照を見る）", "VG Pair"), ("対照と風向き", "Pitch Angle Pair")):
    for fw in (False, True):
        g = [r for r in J if (r["見込み"], r["組"], r["前だけで学ぶ"]) == (way, group, fw)]
        if len(g) < 5:
            continue
        yes = lambda r, k, wide, unit="7 日": bool(stats.t.sf((r["D"] + k) / (wide * r[unit]["SE"]), r[unit]["後の単位"] - 1) < 0.05)
        z = [r["7 日"]["z"] for r in g]
        out.append({"見込み": way, "組": group, "前だけで学ぶ": fw, "数": len(g), "z の二乗平均の根（7 日）": (sum(x * x for x in z) / len(z)) ** 0.5,
                    "t 分布だけで出る値": (sum((r["7 日"]["後の単位"] - 1) / (r["7 日"]["後の単位"] - 3) for r in g) / len(g)) ** 0.5, "後の単位": sorted({r["7 日"]["後の単位"] for r in g}),
                    "判定 1 が「はい」": {str(k): sum(yes(r, k, 1) for r in g) for k in UP}, "厳しい側が「はい」": {str(k): sum(yes(r, k, 1.25) for r in g) for k in UP},
                    "10 分・片側（上がった）": sum(yes(r, 0, 1, "10 分") for r in g), "10 分・両側": sum(min(r["10 分"]["p"], 1 - r["10 分"]["p"]) < 0.025 for r in g),
                    "7 日・片側（上がった）": sum(yes(r, 0, 1) for r in g), "7 日・片側（下がった）": sum(r["7 日"]["p"] > 0.95 for r in g)})
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for r in out:
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})
