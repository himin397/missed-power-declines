"""段階 68 の計算の前の確かめ：改修より前の年（基準 2018-07〜・窓 2019-10〜2020-02）の実データで、群 A の窓の出力を、定格の 97% より低い行だけ 2% 上げて、当てはめ直す。
①実際の分け方の D が、上げた分（使った行の発電量に対する割合）だけ動くか ②ほかの分け方の D の動きが、193 の power() の近似（e の大きい側にいる本当の A の割合 − 小さい側の割合）に合うか。本番の年は使わない。
使い方：.venv/bin/python -I 実験/195_段階68_入れた上がりが戻るか.py <配列2 のフォルダ> <変化の無い年の CSV>（約 1 分）"""
import importlib.util
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
s_ = importlib.util.spec_from_file_location("m193", os.path.join(HERE, "193_改修の済んだ群と途中の群.py"))
Z = importlib.util.module_from_spec(s_)
s_.loader.exec_module(Z)
UP, BASE, WIN, MANY = .02, "2018", "2019-10", 12                          # 上げる割合・基準の年・窓・分け方の数


def init(folder):
    Z.init(folder, 2020)
    p, s = Z.G["power"].copy(), Z.cut(Z.months(WIN, Z.LEN))
    share = []
    for t in Z.A:
        i = Z.H.T.index(t)
        x, ok = p[s, i], Z.G["ok"][s, i]
        low = x < .97 * Z.H.RATED
        share.append(x[ok & low].sum() / x[ok].sum())
        p[s, i] = np.where(low, x * (1 + UP), x)
    Z.G.update(power=p, share=float(np.mean(share)))


def again(job):
    return Z.one(job), Z.G["share"]


if __name__ == "__main__":
    folder, null = sys.argv[1:3]
    J = [(*j[:6], [v for v in j[6] if v[0] == WIN]) for j in Z.jobs("変化の無い年", Z.works()) if j[0] == "群" and j[2] == BASE and int(j[1]) < MANY]
    with get_context("spawn").Pool(6, init, (folder,)) as p:
        got = p.map(again, J, chunksize=4)
    up = {(r[1], r[4]): r[8] for v, _ in got for r in v}
    q = pd.read_csv(null, float_precision="round_trip", dtype={"分け方": str, "組": str, "窓": str})
    q = q[(q["種類"] == "群") & (q["組"] == BASE) & (q["窓"] == WIN)]
    old = {(n, i): m for n, i, m in zip(q["分け方"], q["i"], q["m"])}
    D = lambda v, n, a, b: 50 * (np.mean([v[str(n), t] for t in a]) - np.mean([v[str(n), t] for t in b]))
    d = 100 * UP * got[0][1]
    print(f"上げた分（使った行の発電量に対して）{d:+.2f}%")
    far = []
    for n, (a, b) in enumerate(Z.splits("群", "変化の無い年")[:MANY]):
        w = np.mean([t in Z.A for t in a]) - np.mean([t in Z.A for t in b])
        x, y = D(old, n, a, b), D(up, n, a, b)
        far.append(y - x - d * w)
        print(f"分け方 {n}：そのまま {x:+.2f}・上げた後 {y:+.2f}・動き {y - x:+.2f}・近似 {d * w:+.2f}")
    print(f"動きと近似の差：最大 {max(map(abs, far)):.2f} ポイント")
