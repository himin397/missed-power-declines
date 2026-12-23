"""段階 15 の事後の確かめ 2（結果を見た後・判定には使わない）：まとめ方 6 通りのそれぞれで、閾値も同じまとめ方で作り直した時の判定を並べる。
使い方：.venv/bin/python -I 実験/72_段階15_まとめ方ごとの判定.py <出力の JSON（まだ無いもの）>
"""
import importlib.util
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
D15 = os.path.join(os.path.dirname(HERE), "結果", "生", "段階15")
s = importlib.util.spec_from_file_location("m64", os.path.join(HERE, "64_まとめて見る_集計.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)


def main():
    r = pd.read_csv(os.path.join(D15, "実際.csv"))
    nul = pd.concat([pd.read_csv(os.path.join(D15, f)) for f in ("揺れ_A_2017-2018.csv", "揺れ_A_2019-2021.csv", "揺れ_B_2017-2021.csv")], ignore_index=True)
    out = {}
    for w in M.WAYS:
        T = M.table(nul, w)
        S = M.real(r, T, w)
        z = {(v["比べ方"], v["基の数"]): v for v in M.null(T)}
        out[w] = {k: {"推定%": v["推定%"], "閾値%": v["主"]["閾値%（低い側・高い側）"], "参考区間%": v["主"]["参考区間90%"], "側": v["主"]["閾値の外"]} for k, v in S.items()}
        for c, k in (("A", "A_2024"), ("B", "B_2025")):
            out[w][k]["揺れSD%"] = round(z[(c, 9)]["揺れSD%"], 2)
    M.save(out, sys.argv[1])


if __name__ == "__main__":
    main()
