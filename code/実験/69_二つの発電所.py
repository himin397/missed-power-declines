"""段階 16-4：段階 14・15 で決めた方法を、変えずに別の発電所（Penmanshiel）へ当てる。1 基ずつのずれ e を計算するだけで、判定は `70` で行う。
手順と期間は `結果/段階16_取り決め_….md`（確かめの期間の値を見る前・指紋あり）のとおり。

- 推定の本体は `hot_suitei.py`（段階 14・15 と同じファイル）。発電所ごとに違うのは、下の SITES の表の値だけ
- 一基＝段階 14 の形（設計の期間・確かめの期間）。組＝段階 15 の形（くじの 6 基 対 残り 8 基）
- Hill of Towie でも、くじで選んだ 14 基だけで同じ「組」を計算し、基の数をそろえて並べる
使い方（.venv/bin/python -I 実験/69_二つの発電所.py に続けて）：
  一基 <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）> <設計 か 確かめ>
  組 <発電所> <配列のフォルダ> <出力の CSV（まだ無いもの）> <比べ方 A/B…> <年…>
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


M63 = load("m63", "63_まとめて見る.py")
METHOD, BAND, WS, KS = M63.M59.METHOD, M63.M59.BAND, M63.M59.WS, M63.M59.KS       # 段階 14 で決めたもの
SITES = {
    "HillOfTowie": {"T": tuple(M63.H.T), "first": 2016, "last": 2021, "rated": 2300.0, "design": ("2017-01", "2019-01"), "confirm": ("2019-01", "2021-09"),
                    "A": (2017, 2018, 2019, 2020, 2021), "B": (2017, 2018, 2019, 2020, 2021)},
    "Penmanshiel": {"T": tuple(f"T{k:02d}" for k in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)), "first": 2018, "last": 2023, "rated": 2050.0,
                    "design": ("2019-07", "2021-07"), "confirm": ("2021-07", "2024-01"), "A": (2019, 2020, 2021, 2022, 2023), "B": (2020, 2021, 2022, 2023)}}
PICK, TREAT, SPLITS, SEED = 14, 6, 31, 20261217
G = {}


def suitei(site):
    """hot_suitei を、この発電所の値で使えるようにした写し（ほかの読み込みには影響しない）"""
    s, h = SITES[site], load("hs_" + site, "hot_suitei.py")
    h.T, h.T0, h.RATED = list(s["T"]), np.datetime64(f"{s['first']}-01-01T00:00"), s["rated"]
    return h


def read(h, site, folder, end):
    """配列を、最初の年から end（月の始まり）の前までつなぐ。行の数が end とちょうど合わなければ止まる（設計用のフォルダに、確かめの期間の配列が入っていれば止まる）"""
    last = int(str(np.datetime64(end, "M") - 1)[:4])
    z = [np.load(os.path.join(folder, f"{y}.npz")) for y in range(SITES[site]["first"], last + 1)]
    D = {k: np.concatenate([a[k] for a in z]) for k in ("power", "yaw", "ok")}
    n = h.slot(np.datetime64(np.datetime64(end, "M"), "D"))
    if D["ok"].shape != (n, len(h.T)):
        raise RuntimeError(f"配列の形が違う：{D['ok'].shape}・あるべき形 {(n, len(h.T))}")
    return D


def init(site, folder, end):
    os.environ["OMP_NUM_THREADS"] = "1"
    h = suitei(site)
    D = read(h, site, folder, end)
    G.update(h=h, D=D, dir=h.farm_direction(D["yaw"], D["ok"]), dirs={})


def solo(job):
    """段階 14 の 59 の one と同じ（相手＝自分以外の全部）"""
    i, cut, W, base, bW, ks = job
    h = G["h"]
    E, B = h.months(cut, W)[0], h.months(base, bW)[0]
    r = h.estimate(G["D"], G["dir"], i, [j for j in range(len(h.T)) if j != i], E, B, METHOD, BAND, inject=tuple(ks))
    return [{"turbine": h.T[i], "cut": str(cut), "W": W, "base": str(base), "bW": bW, "k": k, **x} for k, x in zip(ks, r)]


def spans(h, con, y):
    """段階 15 の 63 の spans と同じ期間"""
    s = lambda a, b: np.arange(h.slot(np.datetime64(a, "D")), h.slot(np.datetime64(b, "D")))
    return s(f"{y}-04-01", f"{y}-09-01"), (s(f"{y - 1}-06-01", f"{y}-03-01") if con == "A" else s(f"{y - 1}-04-01", f"{y - 1}-09-01"))


def direction(k, members):
    """選んだ 14 基だけから求めた風向き（Hill は 21 基のうち 14 基。Penmanshiel は全部なので、発電所の風向きと同じ）"""
    if k not in G["dirs"]:
        ix = list(members)
        G["dirs"][k] = G["h"].farm_direction(G["D"]["yaw"][:, ix], G["D"]["ok"][:, ix])
    return G["dirs"][k]


def group(job):
    con, y, k, role, i, refs, members = job
    h = G["h"]
    E, B = spans(h, con, y)
    return [{"con": con, "year": y, "split": k, "role": role, "turbine": h.T[i], **h.estimate(G["D"], direction(k, members), i, list(refs), E, B, METHOD, BAND)}]


def plan_solo(site, part):
    c, n = M63.M59.cuts, len(SITES[site]["T"])
    if part == "設計":                          # 月ごとにずらす（重なりあり）
        return [(i, x, W, x - 12, 12, (0.0,)) for W in WS for x in c(*SITES[site]["design"], W) for i in range(n)]
    return [(i, x, W, x - 12, 12, KS) for W in WS for x in c(*SITES[site]["confirm"], W, W) for i in range(n)]


def splits(n):
    """くじ：n 基から 14 基を選び、そのうち 6 基を「直した」側にする。番号が同じなら、年と比べ方が違っても同じ組"""
    out = {}
    for k in range(SPLITS):
        x = np.random.default_rng([SEED, n, k]).permutation(n)[:PICK]
        out[k] = (tuple(sorted(int(v) for v in x[:TREAT])), tuple(sorted(int(v) for v in x[TREAT:])))
    if len(set(out.values())) != SPLITS:
        raise RuntimeError("同じ組が 2 回出た")
    return out


def plan_group(site, cons, years):
    out = []
    for con in cons:
        for y in years:
            if y not in SITES[site][con]:
                sys.exit(f"止める：{site} の {con} は {SITES[site][con]} の中から")
            for k, (a, b) in splits(len(SITES[site]["T"])).items():
                m = tuple(sorted(a + b))
                out += [(con, y, k, "直した", i, b, m) for i in a] + [(con, y, k, "そのまま", i, tuple(j for j in b if j != i), m) for i in b]
    return out


def until(site, what, rest):
    """読む配列の終わり（この月の始まりの前まで）。設計は設計の期間の終わりまで＝`68 --まで` で作った設計用の配列を渡す。ほかは、使う年の終わりまで"""
    if what == "組":
        return f"{max(int(a) for a in rest if a not in ('A', 'B')) + 1}-01"
    if rest[0] == "設計":
        return SITES[site]["design"][1]
    return f"{int(str(np.datetime64(SITES[site]['confirm'][1], 'M') - 1)[:4]) + 1}-01"


def main():
    what, site, folder, out = sys.argv[1:5]
    rest = sys.argv[5:]
    if os.path.exists(out):
        sys.exit(f"止める：出力が既にある {out}")
    if what == "一基" and rest in (["設計"], ["確かめ"]):
        J, f = plan_solo(site, rest[0]), solo
    elif what == "組" and {"A", "B"} & set(rest):
        J, f = plan_group(site, [a for a in rest if a in ("A", "B")], [int(a) for a in rest if a not in ("A", "B")]), group
    else:
        sys.exit("止める：使い方が違う")
    print(len(J), "回の当てはめ・配列は", until(site, what, rest), "の前まで", flush=True)
    with get_context("spawn").Pool(6, init, (site, folder, until(site, what, rest))) as pool:
        d = pd.DataFrame([x for r in pool.imap(f, J, chunksize=8) for x in r])
    d.to_csv(out, index=False)
    print(out, len(d), "行・値の無い行", int(d["e"].isna().sum()))


if __name__ == "__main__":
    main()
