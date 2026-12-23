"""段階 75 の事後の確かめ（Codex round-100 の重大 3・4・推奨 7・8 を受けて。**結果を見た後に足した。判定は変えない**）
1. 2 時間の組の内訳（入・切がそろう／片側だけ）と、そろう組だけの D・p。組を「入とその次の切」に組み替えた p
2. p が 0.05 の近くの補助（SMV5・落とさない）を、入れ替え 20 万回 × 3 つの乱数で
3. 主判定の範囲（助けられる側は 220 度より小さい）での、落とした行
4. 相手 4 基の見込みで、風向きからも自分を除いた時の、組の時の入と切の差
使い方：.venv/bin/python -I 実験/235_段階75の事後.py <データのフォルダ> <計算の CSV> <出力の JSON（まだ無いもの）>"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

s = importlib.util.spec_from_file_location("m228", os.path.join(os.path.dirname(os.path.abspath(__file__)), "228_向きをずらす試験.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)


def pairs(x):
    g = x.groupby(x["時間"] // 2)["入"].agg(["min", "max"])
    both = g.index[(g["min"] == 0) & (g["max"] == 1)]
    return both, {"そろう": len(both), "入だけ": int((g["min"] == 1).sum()), "切だけ": int((g["max"] == 0).sum())}


def p_many(x, sign, n=200000):
    on, e, f = x["入"].to_numpy() == 1, x["実際"].to_numpy(float), x["見込み"].to_numpy(float)
    u, k = np.unique(x["時間"].to_numpy() // 2, return_inverse=True)
    S = np.array([np.bincount(k, v * m, len(u)) for m in (on, ~on) for v in (e, f)])
    d0, out = M.ratio(S.sum(1)), []
    for seed in (1, 2, 3):
        W = np.random.default_rng(seed).random((n, len(u))) < .5
        d = M.ratio(np.array([np.where(W, S[(j + 2) % 4], S[j]).sum(1) for j in range(4)]))
        out.append(float((sign * d[np.isfinite(d)] >= sign * d0 - 1e-12).mean()))
    return out


def main(folder, table, out):
    q = pd.read_csv(table, float_precision="round_trip", dtype={"時": str})
    X, E, sign, R = M.pick(q), M.pick(q, True), {"ずらす側": -1, "助けられる側": 1}, {}
    for k in sign:
        both, n = pairs(X[k])
        y = X[k][(X[k]["時間"] // 2).isin(both)]
        R[k] = {"組の内訳": n, "そろう組だけ": M.test(y, sign[k]), "そろう組だけの幅": M.width(y), "組を（入・次の切）に組み替えた時の p": M.test(X[k].assign(時間=X[k]["時間"] + 1), sign[k])["p"], "主判定の p（20 万回 × 3）": p_many(X[k], sign[k]), "落とさない補助の p（20 万回 × 3）": p_many(E[k], sign[k]),
                "落とした行 ÷ 全部［入・切］（主判定の範囲）": [[int(((E[k]["入"] == a) & (E[k]["使える"] == 0)).sum()), int((E[k]["入"] == a).sum())] for a in (1, 0)]}
    A, T = M.tens(folder, False), M.table(folder)
    d0, v = M.farm(A)
    keep, R["相手 4 基：風向きからも自分を除いた時（組の時は、主と同じ決め方）"] = M.REF, {}
    h, Z = M.hour(A["time"].to_series()), []
    for i in keep:
        M.REF = tuple(j for j in keep if j != i)
        d, _ = M.farm(A)
        M.REF = keep
        u, y, f, good = M.expect(A, d, i)
        z = pd.DataFrame({"時": A["time"][u].astype(str), "時間": h[u], "入": h[u] % 2, "実際": y, "見込み": f, "命令": M.command(T, d0, v)[u]})[good]
        z = z[(z["見込み"] >= M.LEAST) & (z["命令"] >= M.LIMIT)]
        Z.append(z)
        R["相手 4 基：風向きからも自分を除いた時（組の時は、主と同じ決め方）"][str(i)] = M.test(z, 0)
    R["相手 4 基：風向きからも自分を除いた時（組の時は、主と同じ決め方）"]["合わせて"] = M.test(pd.concat(Z), 0)
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1)
    for k, v in R.items():
        print("##", k)
        for a, b in v.items():
            print("  ", a, json.dumps(b, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
