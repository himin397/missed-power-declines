"""段階 69 の計算の前の確かめ：200 の見込みの部品 guess() に、段階 14 と同じ相手（20 基）・同じ期間・同じ作業の外し方・補正なしの風向きを渡すと、段階 14 の T13 の値（行の数・ずれ）に戻るか。使うのは 2020-10〜2022-06 だけ（2026 年は使わない）。
使い方：.venv/bin/python -I 実験/203_段階69_見込みの部品を段階14と照らす.py <配列2 のフォルダ> <段階 14 の T13の改修.csv>（約 10 秒）"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import csv
import importlib.util
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


Z, W = load("m200", "200_入り切りの試験で見えるか.py"), load("m193", "193_改修の済んだ群と途中の群.py")
H = Z.H
D = H.load(sys.argv[1], range(2016, 2023))
t = D["time"]
ok = H.mask_works(D["ok"], {i: (a, str(np.datetime64(np.datetime64(b, "M") + 1, "D") - 1)) for i, (a, b) in W.works().items()})      # 段階 14 と同じ：作業の最後の日のある月の終わりまで外す
old = {int(r["W"]): r for r in csv.DictReader(open(sys.argv[2], encoding="utf-8")) if r["turbine"] == "T13"}
at = lambda a, b: (t >= np.datetime64(a)) & (t < np.datetime64(b))
bad = 0
for months in (3, 6, 9):
    end = str(np.datetime64("2021-10", "M") + months)
    Z.G.update({"power": D["power"], "ok": ok, "dir": H.farm_direction(D["yaw"], D["ok"]), "fit": at("2020-10-01", "2021-10-01"), "w": np.flatnonzero(at("2021-10-01", end + "-01")), "ref": tuple(H.T)})
    k, n, e, f = Z.guess("T13", H.T)
    got, want = (k, len(n), e.sum() / f.sum() - 1), old[months]
    same = got[0] == int(want["n_b"]) and got[1] == int(want["n_e"]) and abs(got[2] - float(want["e"])) < 1e-9
    bad += not same
    print(f"T13・相手 20 基・{months} か月：学んだ行 {got[0]}・見た行 {got[1]}・{100 * got[2]:+.4f}%（段階 14：{want['n_b']}・{want['n_e']}・{100 * float(want['e']):+.4f}%）", "同じ" if same else "違う")
raise SystemExit(bool(bad))
