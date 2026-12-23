"""段階 80 の指紋の前の数え（見直し係の候補 5）：洋上で、出力を δ 下げると、行を外す条件（出力が定格の 85% より低く、翼の角度がふだんより 3 度を越えて大きい）に新しく当たる行は、どれだけあるか。
入力の配列を数えるだけで、ずれも拾えた割合も出さない。使い方：.venv/bin/python -I 実験/251_洋上の行の印の数え.py <段階27/配列 のフォルダ>
"""
import importlib.util
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m108", os.path.join(HERE, "108_PrincessAmaliaの整理.py"))
P = importlib.util.module_from_spec(s)
s.loader.exec_module(P)
FIRST, DAY = np.datetime64("2008-01-01"), 144


def main():
    d = sys.argv[1]
    a, z = (int((np.datetime64(v) - FIRST).astype(int)) * DAY for v in ("2012-01-01", "2015-10-01"))
    p, tilt, ok = (np.array(np.load(os.path.join(d, k + ".npy"), mmap_mode="r")[a:z]) for k in ("power", "pitch", "ok_主"))
    R = {}
    mid = [float(np.median(tilt[q, i])) for i in range(p.shape[1]) for q in [ok[:, i] & (p[:, i] >= .3 * P.RATED) & (p[:, i] <= .8 * P.RATED) & np.isfinite(tilt[:, i])]]
    below = ok & (p < .97 * P.RATED)
    for drop in (.02, .03, .05, .10):
        new = below & (p >= P.LOW * P.RATED) & (p * (1 - drop) < P.LOW * P.RATED) & (tilt > np.array(mid) + P.TILT)
        by = np.where(new, p, 0).sum(0) / np.where(below, p, 0).sum(0)
        R[f"{drop * 100:g}%"] = {"新しく外れうる行 ÷ 使う行 %": 100 * float(new.sum() / ok.sum()), "同・下げる行の発電量に占める割合 %（全部）": 100 * float(np.where(new, p, 0).sum() / np.where(below, p, 0).sum()), "同・風車ごとのいちばん大きい値 %": 100 * float(by.max())}
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
