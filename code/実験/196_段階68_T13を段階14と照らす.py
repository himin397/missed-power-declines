"""段階 68 の計算の前の確かめ：193 の当てはめの部品 rise() に、段階 14 と同じ相手（20 基）・同じ期間・同じ作業の外し方を渡すと、段階 14 の T13 の値に、値まで戻るか。続けて、相手と基準を 1 つずつ替えた時の値（どこで違いが出るか）。改修より後の窓は 2021-10〜2022-03 だけ（T13 のほかの 20 基にとっては改修の前）。
使い方：.venv/bin/python -I 実験/196_段階68_T13を段階14と照らす.py <配列2 のフォルダ> <段階 14 の T13の改修.csv>（約 20 秒）"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import csv
import importlib.util
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m193", os.path.join(HERE, "193_改修の済んだ群と途中の群.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
folder, path = sys.argv[1:3]
H = Z.H
D = H.load(folder, range(2016, 2023))
d, me = H.farm_direction(D["yaw"], D["ok"]), H.T.index("T13")
same = H.mask_works(D["ok"], {i: (a, str(np.datetime64(np.datetime64(b, "M") + 1, "D") - 1)) for i, (a, b) in Z.works().items()})      # 段階 14 と同じ：作業の最後の日のある月の終わりまで外す
get = lambda ok, refs, base, n: Z.rise(D["power"], ok, d, me, refs, Z.cut(Z.months(base, 12)), [Z.cut(Z.months("2021-10", n))])
every = [j for j in range(21) if j != me]
old = {int(r["W"]): r for r in csv.DictReader(open(path, encoding="utf-8")) if r["turbine"] == "T13"}
bad = 0
for n in (3, 6, 9):
    k, ((m, e),) = get(same, every, "2020-10", n)
    ok = k == int(old[n]["n_b"]) and m == int(old[n]["n_e"]) and abs(e - float(old[n]["e"])) < 1e-9
    bad += not ok
    print(f"相手 20 基・基準 2020-10 から・{n} か月：{100 * e:+.3f}%（段階 14 {100 * float(old[n]['e']):+.3f}%）", "同じ" if ok else "違う")
for name, refs in (("20 基", every), ("18 基（T06・T16 を除く）", [H.T.index(t) for t in (*Z.A, *Z.B)]), ("群 A", [H.T.index(t) for t in Z.A]), ("群 B", [H.T.index(t) for t in Z.B])):
    print(f"相手 {name}・5 か月：" + "・".join(f"基準 {b} から {100 * get(same, refs, b, 5)[1][0][1]:+.2f}%" for b in ("2020-07", "2020-10")))
raise SystemExit(bool(bad))
