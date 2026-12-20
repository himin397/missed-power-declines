"""段階 15-2：直した風車の組と、直していない風車の組を比べる。何基まとめれば何 % の変化が見えるか。
手順と期間は `結果/段階15_取り決め_….md`（2024-03 より後の出力を見る前・指紋あり）のとおり。

- 1 基ずつのずれ e は段階 14 と同じ方式（`hot_suitei.py`・回帰・全部の範囲）。**相手は「直していない組」だけ**（直していない組の 1 基を見る時は、その組の残り）
- 比べ方 2 通り：A＝変える前の 6 月〜2 月で当て、4〜8 月を見る（2024 年の形）。B＝前の年の 4〜8 月で当て、4〜8 月を見る（2025 年の形）
- 変化の無い年（2017〜2021 年）で、実際の 9 基と、くじで選んだ 9 基（年と比べ方をまたいで同じ組）を計算し、まとめた値の揺れを測る
使い方（.venv/bin/python -I 実験/63_まとめて見る.py に続けて）：
  揺れ <配列のフォルダ> <出力の CSV（まだ無いもの）> <比べ方 A/B…> <年…>
  揺れ_T21 <同上>   … 本番で T21 が短くなる分（3 月 14 日〜5 月 2 日）を、変化の無い年でも外した感度の確かめ（本番の前に決めた）
  実際 <配列のフォルダ> <出力の CSV（まだ無いもの）>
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


H = load("hs", "hot_suitei.py")
M59 = load("m59", "59_HillOfTowieの確かめ.py")
METHOD, BAND = M59.METHOD, M59.BAND
TUNED = tuple(H.T.index(t) for t in ("T02", "T03", "T06", "T08", "T09", "T13", "T16", "T20", "T21"))
PLAIN = tuple(i for i in range(21) if i not in TUNED)
SPLITS = 30                                   # 変化の無い年で試す、くじの組の数
SHUFFLES = 200                                # 2024 年の中での、くじの組の数
SEED = 20261216
NULL_YEARS = (2017, 2018, 2019, 2020, 2021)
YEARS = {"揺れ": range(2016, 2022), "実際": range(2016, 2026)}    # 揺れの計算は、2022 年より後の配列を読まない
LATE = {H.T.index("T21"): ("2024-03-14", "2024-05-02")}     # T21 だけ後から入った。入る前の分を 2024 年の比べる期間から外す
DAY = ("2024-03-14", "2024-03-14")                            # 8 基に入れた日
G = {}


def spans(con, y):
    """比べ方と年 → （比べる期間, 決める期間）の行の番号"""
    s = lambda a, b: np.arange(H.slot(np.datetime64(a, "D")), H.slot(np.datetime64(b, "D")))
    E = s(f"{y}-04-01", f"{y}-09-01")
    return E, (s(f"{y - 1}-06-01", f"{y}-03-01") if con == "A" else s(f"{y - 1}-04-01", f"{y - 1}-09-01"))


def splits(n, start=1):
    """くじの 9 基。番号が同じなら、年と比べ方が違っても同じ組。実際の 9 基と同じ組が出たら引き直す"""
    out = {}
    for k in range(start, start + n):
        rng = np.random.default_rng([SEED, k])
        while True:
            s = tuple(sorted(int(i) for i in rng.choice(21, 9, replace=False)))
            if s != TUNED:
                break
        out[k] = s
    return out


def init(folder, years, t21=False):
    os.environ["OMP_NUM_THREADS"] = "1"
    D = H.load(folder, years)
    G["dir"] = H.farm_direction(D["yaw"], D["ok"])
    D["ok"] = H.mask_works(H.mask_works(D["ok"], M59.off_periods()), LATE)
    G["D"], G["T21"] = D, ({None: None} if t21 else None)          # 空でない辞書＝外す版を使う印


def data(con, y):
    """揺れ_T21 の時だけ、本番で T21 を外した期間に当たる所（A はその年・B は決める期間のある前の年）で T21 を外した写しを返す"""
    if not G.get("T21"):
        return G["D"]
    z = y if con == "A" else y - 1
    if z not in G["T21"]:
        G["T21"][z] = {**G["D"], "ok": H.mask_works(G["D"]["ok"], {i: (f"{z}{a[4:]}", f"{z}{b[4:]}") for i, (a, b) in LATE.items()})}
    return G["T21"][z]


def one(job):
    con, y, k, role, i, refs = job
    E, B = spans(con, y)
    r = H.estimate(data(con, y), G["dir"], i, list(refs), E, B, METHOD, BAND)
    return {"con": con, "year": y, "split": k, "role": role, "turbine": H.T[i], **r}


def jobs(con, y, sets):
    """sets＝{番号: 9 基}。直した側は残り 12 基を相手に、直していない側は自分以外の 11 基を相手に"""
    out = []
    for k, s in sets.items():
        c = tuple(i for i in range(21) if i not in s)
        out += [(con, y, k, "直した", i, c) for i in s] + [(con, y, k, "そのまま", i, tuple(j for j in c if j != i)) for i in c]
    return out


def run(J, folder, years, out, t21=False):
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    print(len(J), "回の当てはめ", flush=True)
    with get_context("spawn").Pool(6, init, (folder, list(years), t21)) as pool:
        d = pd.DataFrame(list(pool.imap(one, J, chunksize=8)))
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["e"].isna().sum()))


def main():
    what, folder, out = sys.argv[1:4]
    if what in ("揺れ", "揺れ_T21"):
        cons = [a for a in sys.argv[4:] if a in ("A", "B")]
        years = [int(a) for a in sys.argv[4:] if a not in ("A", "B")]
        if not cons or not years or not set(years) <= set(NULL_YEARS):
            sys.exit(f"止める：比べ方は A・B、年は {NULL_YEARS} の中から")
        run([j for c in cons for y in years for j in jobs(c, y, {0: TUNED, **splits(SPLITS)})], folder, YEARS["揺れ"], out, what == "揺れ_T21")
    elif what == "実際":
        run(jobs("A", 2024, {0: TUNED, **splits(SHUFFLES, 1001)}) + jobs("B", 2025, {0: TUNED}), folder, YEARS[what], out)
    else:
        sys.exit("止める：揺れ・揺れ_T21・実際")


if __name__ == "__main__":
    main()
