"""段階 17-1：「2 期間続けて外れた時だけ警報」などの候補を比べるための、1 基ずつのずれ e を計算する。判定はしない（`76` で行う）。
推定の方法・相手の選び方・配列の読み方は段階 14・16 のまま（`69` の部品をそのまま使う）。新しいのは、比べる期間の取り方だけ。

判定の時期 x（月の始まり）ごとに、**同じ「決める期間」（x の前の 12 か月）** から、3 つのずれを出す：
  e6 ＝ x から 6 か月  ／  e3 ＝ x から 3 か月  ／  e3後 ＝ x+3 から 3 か月（決める期間は x の前のまま。低下した後の月が決める期間に混じらない）
人工の低下は x から始まって続くものとし、3 つの期間の全部に入れる。
x は、設計の期間の始まりから 1 か月ずつ、x+6 が終わりの月を超えない所まで。

使い方（.venv/bin/python -I 実験/75_続けて外れた時の計算.py に続けて）：
  <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）>
"""
import importlib.util
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, rel):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, rel))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


M69 = load("m69", "69_二つの発電所.py")
# 3 か所目。信号は 2018-01 からそろう → 2018 年で学び始め・2019〜2020 年で閾値を作り・2021〜2024 年で確かめる（設計の長さは 2 か所と同じ 24 か月）
M69.SITES["Kelmarsh"] = {"T": tuple(f"T{k:02d}" for k in range(1, 7)), "first": 2018, "last": 2024, "rated": 2050.0, "design": ("2019-01", "2021-01"), "confirm": ("2021-01", "2025-01"), "A": (), "B": ()}
KINDS = {"e6": (0, 6), "e3": (0, 3), "e3後": (3, 3)}           # 名前: （x から何か月後に始まるか, 長さ）
SPAN, BASE = 6, 12


def starts(site):
    """判定の時期 x の並び（設計の期間の始まり〜確かめの期間の終わりの 6 か月前・1 か月ずつ）"""
    s = M69.SITES[site]
    if s["design"][1] != s["confirm"][0]:
        raise RuntimeError("設計の期間と確かめの期間がつながっていない")
    return M69.M63.M59.cuts(s["design"][0], s["confirm"][1], SPAN)


def plan(site):
    return [(kind, x, (i, x + d, W, x - BASE, BASE, M69.KS)) for x in starts(site) for kind, (d, W) in KINDS.items() for i in range(len(M69.SITES[site]["T"]))]


def init(*a):
    """並列の子に渡せるよう、このファイルに置く（中身は 69 のまま）"""
    M69.init(*a)


def one(job):
    kind, x, inner = job
    return [{"x": str(x), "kind": kind, **r} for r in M69.solo(inner)]


def main():
    site, folder, out = sys.argv[1:4]
    if len(sys.argv) != 4 or site not in M69.SITES:
        sys.exit("止める：使い方が違う")
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    J, end = plan(site), M69.until(site, "一基", ["確かめ"])
    print(site, len(J), "回の当てはめ・配列は", end, "の前まで", flush=True)
    with get_context("spawn").Pool(6, init,(site, folder, end)) as pool:
        d = pd.DataFrame([r for g in pool.imap(one, J, chunksize=8) for r in g])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["e"].isna().sum()))


if __name__ == "__main__":
    main()
