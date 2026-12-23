"""段階 15 の事後の確かめ（結果を見た後・判定には使わない）。64 の関数を使わずに数え直し、結果がどこに左右されるかを見る。
1. 主の値（A・B・和・差の半分・閾値・区間）を、標準ライブラリだけで数え直す
2. 変化の無い年の値の中で、実例と同じかそれ以上に外れたものが、何年の何組か
3. 1 基ずつ抜いた時の D の範囲・まとめ方 6 通りの値
使い方：python3 -I 実験/71_段階15_事後の確かめ.py <出力の JSON（まだ無いもの）>
"""
import csv
import json
import os
import statistics as st
import sys
from collections import Counter, defaultdict

D15 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "結果", "生", "段階15")


def read(*names):
    g = defaultdict(lambda: {"直した": {}, "そのまま": {}})
    for n in names:
        with open(os.path.join(D15, n), encoding="utf-8") as f:
            for r in csv.DictReader(f):
                g[r["con"], int(r["year"]), int(r["split"])][r["role"]][r["turbine"]] = (float(r["e"]), int(r["n_e"]))
    return g


def quantile(v, q):
    """numpy の既定と同じ、直線でつなぐ分位点"""
    v = sorted(v)
    x = (len(v) - 1) * q
    i = int(x)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (x - i)


WAYS = {"平均": lambda x: st.fmean(e for e, _ in x), "中央値": lambda x: st.median(e for e, _ in x), "行の重み": lambda x: sum(e * n for e, n in x) / sum(n for _, n in x)}


def D(g, kind="中央値", minus=True, drop=None):
    a, c = ([v for t, v in g[r].items() if t != drop] for r in ("直した", "そのまま"))
    return WAYS[kind](a) - (WAYS[kind](c) if minus else 0)


def summary(nul, real):
    v = {k: D(g) for k, g in nul.items()}
    A, B = D(real["A", 2024, 0]), D(real["B", 2025, 0])
    sets = {"A": {(y, s): x for (c, y, s), x in v.items() if c == "A"}, "B": {(y, s): x for (c, y, s), x in v.items() if c == "B"}}
    pair = [(y, s) for y, s in sets["A"] if (y + 1, s) in sets["B"]]
    sets["和"] = {k: sets["A"][k] + sets["B"][k[0] + 1, k[1]] for k in pair}
    sets["差の半分"] = {k: (sets["A"][k] - sets["B"][k[0] + 1, k[1]]) / 2 for k in pair}
    out = {}
    for name, e in (("A", A), ("B", B), ("和", A + B), ("差の半分", (A - B) / 2)):
        x = sets[name]
        lo, up = quantile(x.values(), .05), quantile(x.values(), .95)
        far = [k for k, q in x.items() if (q >= e if e > 0 else q <= e)]
        both = [k for k, q in x.items() if abs(q) >= abs(e)]
        out[name] = {"推定%": round(e * 100, 2), "閾値%": [round(lo * 100, 2), round(up * 100, 2)], "参考区間%": [round((e - up) * 100, 2), round((e - lo) * 100, 2)], "件": len(x),
                     "実例と同じ向きに、同じか大きく外れた組": len(far), "その年ごと": dict(Counter(y for y, _ in far)), "向きを問わない時": len(both), "向きを問わない時の年ごと": dict(Counter(y for y, _ in both)),
                     "実際の 9 基だけ（年ごと）%": {y: round(q * 100, 2) for (y, s), q in sorted(x.items()) if s == 0}}
    return out


def main():
    if os.path.exists(sys.argv[1]):
        sys.exit("止める：出力が既にある")
    real = read("実際.csv")
    S = {"主": summary(read("揺れ_A_2017-2018.csv", "揺れ_A_2019-2021.csv", "揺れ_B_2017-2021.csv"), real), "感度（T21）": summary(read("揺れ_T21_AB_2017-2021.csv"), real)}
    for name, k in (("A 2024", ("A", 2024, 0)), ("B 2025", ("B", 2025, 0))):
        g = real[k]
        one = {t: D(g, drop=t) for r in g.values() for t in r}
        s = sorted(one, key=one.get)
        S[name] = {"1 基ずつ抜いた時の D%": {"一番小さい": [s[0], round(one[s[0]] * 100, 2)], "一番大きい": [s[-1], round(one[s[-1]] * 100, 2)]},
                   "まとめ方 6 通り%": {f"{w}{'−そのまま' if m else ''}": round(D(g, w, m) * 100, 2) for w in WAYS for m in (False, True)},
                   "変えた 9 基の中央値%": round(WAYS["中央値"](g["直した"].values()) * 100, 2), "そのままの 12 基の中央値%": round(WAYS["中央値"](g["そのまま"].values()) * 100, 2),
                   "変えた 9 基のうち、そのままの中央値より上": sum(e > WAYS["中央値"](g["そのまま"].values()) for e, _ in g["直した"].values()),
                   "1 基ずつの範囲%": {r: [round(min(e for e, _ in g[r].values()) * 100, 2), round(max(e for e, _ in g[r].values()) * 100, 2)] for r in g}}
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        json.dump(S, f, ensure_ascii=False, indent=1)
    print(json.dumps(S, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
