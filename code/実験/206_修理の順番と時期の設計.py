"""段階 70（確かめ）：修理や保護の順番と時期を、こちらが決められるとしたら、何基・何か月・どの分け方で、何 % の上がりを確かめられるか。何も直していない時期の記録に、計算で上がりを入れて数える。
取り決め＝`結果/段階70_修理の順番と時期を決められる時に何が確かめられるか_取り決め_2026-12-20.md`
  組：くじで選んだ n 基を直し、残りを待たせる。見込みは、待たせる組だけの出力と風向きから（段階 14 からと同じ回帰）。学ぶ 12 か月＋試験の 24 か月
  予定：一斉（真ん中）・2 回・4 回。β＝月ごとのずれ e から、風車ごと・月ごとの平均を引いて、「直した後か」に掛かる大きさ（見込みの発電量で重みを付けた最小二乗）
  片側 p：予定の札を、全部の風車でくじで入れ替えて（999 回）β を出し直し、実際以上になる割合。k80＝「p が 0.05 以下」が 8 割になる、入れた上がり
使い方（.venv/bin/python -I 実験/206_修理の順番と時期の設計.py に続けて）：
  照合 <結果/生>                                … 見込みの部品が、段階 14 の T13 の値に戻るか
  計算 <結果/生> <発電所> <出力の CSV（まだ無いもの）>     … 月ごとの表（発電所＝Hill・Pen・Amalia）
  判定 <計算の CSV…> <出力の JSON（まだ無いもの）>"""
import os

os.environ["OMP_NUM_THREADS"] = "1"
import csv
import importlib.util
import json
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
REFDIR = os.path.join(HERE, "..", "参考")
# 発電所：配列の場所・配列の最初の月・定格・使う期間の終わり（翌月）・学ぶ期間の始まり・直す基の数・組の数・判定に使う n
SITES = {"Hill": {"dir": "段階14/配列2", "first": "2016-01", "end": "2021-09", "rated": 2300.0, "names": tuple(H.T), "starts": ("2016-01", "2017-01", "2018-01", "2018-09"), "n": (4, 8, 12, 16), "sets": 12, "main": 8, "more": 30, "close": 20,
                  "place": ("段階14_HillOfTowie/v2.2.0/Hill_of_Towie_turbine_metadata.csv", "Turbine Name")},
         "Pen": {"dir": "段階17/配列_Pen2", "first": "2018-01", "end": "2024-01", "rated": 2050.0, "names": tuple(f"T{k:02d}" for k in (1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)), "starts": ("2018-07", "2019-07", "2020-07", "2021-01"), "n": (4, 7, 10), "sets": 12, "main": 7, "more": 30, "close": 20,
                 "place": ("段階16_別の発電所/Penmanshiel_WT_static.csv", "Title")},
         "Amalia": {"dir": "段階27/配列", "first": "2008-01", "end": "2015-10", "rated": 2000.0, "names": tuple(f"T{k:02d}" for k in range(1, 61)), "starts": ("2009-01", "2010-01", "2011-01", "2012-10"), "n": (8, 24, 48), "sets": 4, "main": 24, "more": 4, "close": 0, "place": None}}
LEARN, TRIAL, LEAST, TOP, SEED = 12, 24, 432, .97, 70
LENGTHS = (24, 12)
DESIGNS = {"一斉": 1, "2 回": 2, "4 回": 4}
ORDERS, DRAWS = 5, 999
KS = (0.0, .005, .01, .015, .02, .025, .03, .04, .05, .06, .08)
BETTER, LIGHT, NOISY = .003, .022, .10                                    # 判定 1 の差・軽い侵食にあたる上がり・鳴りやすすぎの線（判定に使う一斉は 120 件なので、13 件以上で「比べられない」）
NORMAL = 1.6448536269514722 + 0.8416212335729143                          # 片側 5% の線を、8 割が越えるのに要る、散らばりの倍数（正規分布）
G = {}


# ---------- 読む ----------
def month(v):
    return np.datetime64(v, "M")


def rows(first, a, b):
    """月 a の始まりから月 b の始まりの前までの、行の番号"""
    z = np.datetime64(month(first), "D")
    f = lambda m: int((np.datetime64(month(m), "D") - z).astype(int)) * 144
    return np.arange(f(a), f(b))


def read(raw, site):
    S = SITES[site]
    folder, n = os.path.join(raw, S["dir"]), len(rows(S["first"], S["first"], S["end"]))
    if site == "Amalia":
        D = {k: np.array(np.load(os.path.join(folder, f + ".npy"), mmap_mode="r")[:n]) for k, f in (("power", "power"), ("yaw", "yaw"), ("ok", "ok_主"))}
    else:
        z = [np.load(os.path.join(folder, f"{y}.npz")) for y in range(int(S["first"][:4]), int(str(month(S["end"]) - 1)[:4]) + 1)]
        D = {k: np.concatenate([v[k] for v in z])[:n] for k in ("power", "yaw", "ok")}
    if D["ok"].shape != (n, len(S["names"])):
        raise SystemExit(f"止める：{site} の配列の形が違う {D['ok'].shape}")
    return {**D, "dir": np.round(H.farm_direction(D["yaw"], D["ok"]), 6), "rated": S["rated"], "first": S["first"]}


def start(raw, site):
    G.update(read(raw, site))


# ---------- 組み分け ----------
def near(site):
    """風車どうしの距離（順番を付けるだけなので、緯度経度を平面に直す）"""
    path, col = SITES[site]["place"]
    xy = {}
    for r in csv.DictReader(open(os.path.join(REFDIR, path), encoding="utf-8-sig")):
        d = "".join(c for c in (r[col] or "")[-2:] if c.isdigit())
        if d and f"T{int(d):02d}" in SITES[site]["names"]:
            xy[f"T{int(d):02d}"] = (float(r["Latitude"]), float(r["Longitude"]))
    p = np.array([xy[t] for t in SITES[site]["names"]])
    p = np.column_stack([p[:, 0], p[:, 1] * np.cos(np.deg2rad(p[:, 0].mean()))])
    return np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1))


def teams(site):
    """[(始まり, n, 選び方, 組の番号, 直す風車の番号…)]"""
    S, out = SITES[site], []
    N = len(S["names"])
    for a, b in enumerate(S["starts"]):
        for n in S["n"]:
            for k in range(S["more"] if n == S["main"] else S["sets"]):
                g = np.random.default_rng([SEED, sorted(SITES).index(site), a, n, k])
                out.append((b, n, "くじ", k, tuple(sorted(g.choice(N, n, replace=False).tolist()))))
                if n == S["main"] and k < S["close"]:
                    d = near(site)[int(g.integers(N))]
                    out.append((b, n, "近い所から", k, tuple(sorted(np.argsort(d, kind="stable")[:n].tolist()))))
    return out


# ---------- 見込み ----------
def guess(i, refs, L, E):
    """風車 i を、相手 refs の出力と風向きから見込む。（学んだ行の数, E の中の使えた行の番号, 実際, 見込み）"""
    from sklearn.ensemble import HistGradientBoostingRegressor

    def take(k):
        ref = np.where(G["ok"][np.ix_(k, refs)], G["power"][np.ix_(k, refs)], np.nan)
        use = G["ok"][k, i] & (np.isfinite(ref).sum(1) >= (len(refs) + 1) // 2) & np.isfinite(G["dir"][k])
        r, ref = np.deg2rad(G["dir"][k][use]), ref[use]
        return np.flatnonzero(use), np.column_stack([ref, np.sin(r), np.cos(r), np.nanmedian(ref, 1)]) if len(ref) else None, G["power"][k[use], i].astype(float)
    _, x, y = take(L)
    n, u, e = take(E)
    if len(y) < LEAST or not len(e):
        return len(y), n[:0], e[:0], e[:0]
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y).predict(u)
    return len(y), n, e, f


def monthly(i, refs, begin):
    """学ぶ 12 か月の後の 24 か月の、月ごとの（行の数, 実際の合計, 見込みの合計, 定格の 97% より低い行の実際の合計）と、学んだ行の数"""
    b = month(begin)
    edge = [rows(G["first"], b, b + LEARN + m).size for m in range(TRIAL + 1)]
    z = rows(G["first"], G["first"], b).size
    m, n, e, f = guess(i, refs, np.arange(z, z + edge[0]), np.arange(z + edge[0], z + edge[-1]))
    k = np.searchsorted(np.array(edge[1:]) - edge[0], n, side="right")
    s = lambda v: np.bincount(k, v, TRIAL)
    return m, s(np.ones(len(n))), s(e), s(f), s(np.where(e < TOP * G["rated"], e, 0.0))


def one(job):
    b, n, how, k, team, i = job
    wait = [j for j in range(G["ok"].shape[1]) if j not in team]
    m, c, e, f, low = monthly(i, [j for j in wait if j != i], b)
    return [(b, n, how, k, i, int(i in team), m, q, int(c[q]), e[q], f[q], low[q]) for q in range(TRIAL)]


def compute(raw, site, out):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    J = [(*t, i) for t in teams(site) for i in range(len(SITES[site]["names"]))]
    with get_context("spawn").Pool(6, start, (raw, site)) as p:
        got = [r for v in p.imap(one, J, chunksize=4) for r in v]
    d = pd.DataFrame(got, columns=["始まり", "n", "選び方", "組", "風車", "直す", "学んだ行", "月", "行", "実際", "見込み", "低い"])
    d.insert(0, "発電所", site)
    d.to_csv(out, index=False)
    print(site, "組", len(J) // len(SITES[site]["names"]), "・当てはめ", len(J), "・表の行", len(d), "・使えない月（行が足りない）の割合", round(float((d["行"] < LEAST).mean()), 3), flush=True)


# ---------- 判定 ----------
def times(design, length):
    """直す月（試験の始まりを 0 として、その月の初めから直した後）"""
    k = DESIGNS[design]
    return [int(np.floor(length * (j + 1) / (k + 1) + .5)) for j in range(k)]


def plans(team, N, design, length, g):
    """風車ごとの、直す月（待つ風車は length）を、ORDERS 通り（一斉は 1 通り）"""
    t, out = times(design, length), []
    for _ in range(1 if len(t) == 1 else ORDERS):
        who, s = g.permutation(team), np.full(N, length)
        s[who] = np.array(t)[np.arange(len(who)) * len(t) // len(who)]
        out.append(s)
    return out


def swaps(N):
    """札の入れ替え（0 番は実際のまま）"""
    g = np.random.default_rng([SEED, N])
    return np.vstack([np.arange(N), [g.permutation(N) for _ in range(DRAWS)]])


def maker(w):
    """重み w（風車 × 月）の、風車ごと・月ごとの平均を引く行列 M。使うます（w>0）と一緒に返す。β＝x'My ÷ x'Mx"""
    r, c = np.nonzero(w > 0)
    Z = np.zeros((len(r), sum(w.shape)))
    Z[np.arange(len(r)), r], Z[np.arange(len(r)), w.shape[0] + c] = 1, 1
    v = w[r, c] / w[r, c].mean()
    Q = Z * v[:, None]
    return r, c, np.diag(v) - Q @ np.linalg.pinv(Z.T @ Q, hermitian=True) @ Q.T


def test(e, s, M, r, c, plan, P):
    """KS ごとの片側 p と、上がり 1 あたりの β の動き（入れた上がりの何割が β に出るか）"""
    X = (c[None, :] >= plan[P][:, r]).astype(float)                       # 行＝入れ替え・列＝ます
    XM = X @ M
    h = (1 + e) * s * X[0]
    d = (XM * X).sum(1)
    ok = d > 1e-9
    if not ok[0]:
        return None
    a, b = XM[ok] @ e / d[ok], XM[ok] @ h / d[ok]
    return [float((a + k * b >= a[0] + k * b[0] - 1e-12).mean()) for k in KS], float(b[0]), float(a[0])


def judge_team(job):
    """1 つの組の、長さ × 分け方ごとの結果"""
    key, d = job
    N = d["風車"].max() + 1
    cut = lambda q: d.pivot(index="風車", columns="月", values=q).to_numpy(float)
    n, A, F, B = (cut(q) for q in ("行", "実際", "見込み", "低い"))
    team, P, out = np.flatnonzero(d.groupby("風車")["直す"].first().to_numpy()), swaps(N), []
    for length in LENGTHS:
        w = np.where(n[:, :length] >= LEAST, F[:, :length], 0.0)
        r, c, M = maker(w)
        e, s = A[r, c] / F[r, c] - 1, B[r, c] / A[r, c]
        for design in DESIGNS:
            g = np.random.default_rng([SEED, 1, sorted(SITES).index(key[0]), list(SITES[key[0]]["starts"]).index(key[1]), key[2], key[4], int(key[3] == "くじ"), length, DESIGNS[design]])
            for o, plan in enumerate(plans(team, N, design, length, g)):
                v = test(e, s, M, r, c, plan, P)
                out.append((*key, length, design, o, v, float((w > 0).mean())))
    return out


def reach(rate):
    """8 割になる上がり %（きざみの間は直線）。届かなければ None"""
    for j, v in enumerate(rate):
        if v >= .8:
            return 100 * (KS[j] if j == 0 else KS[j - 1] + (KS[j] - KS[j - 1]) * (.8 - rate[j - 1]) / (v - rate[j - 1]))
    return None


def check_table(d):
    """表の組が、期待する集合と過不足なく 1 つずつ"""
    for site, v in d.groupby("発電所"):
        N, T = len(SITES[site]["names"]), teams(site)
        want = {(b, n, how, k, i, m): int(i in team) for b, n, how, k, team in T for i in range(N) for m in range(TRIAL)}
        got = list(zip(v["始まり"], v["n"], v["選び方"], v["組"], v["風車"], v["月"]))
        if len(got) != len(want) or any(want.get(g) != t for g, t in zip(got, v["直す"])) or len(set(got)) != len(got):
            raise SystemExit(f"止める：{site} の表の組が、期待する組と違う")
    if not np.isfinite(d[["行", "実際", "見込み", "低い"]].to_numpy(float)).all():
        raise SystemExit("止める：値の無い行がある")


def decide(*a):
    *paths, out = a
    d = pd.concat([pd.read_csv(p, float_precision="round_trip") for p in paths], ignore_index=True)
    check_table(d)
    with get_context("spawn").Pool(6) as p:
        got = [r for v in p.imap(judge_team, list(d.groupby(["発電所", "始まり", "n", "選び方", "組"])), chunksize=2) for r in v]
    R = {}
    for site in [s for s in SITES if s in set(d["発電所"])]:
        for n, how in dict.fromkeys((g[2], g[3]) for g in got if g[0] == site):
            for length in LENGTHS:
                for design in DESIGNS:
                    v = [g for g in got if g[0] == site and g[2:4] == (n, how) and g[5:7] == (length, design)]
                    use = [g for g in v if g[8] is not None]
                    rate = [float(np.mean([g[8][0][j] <= .05 for g in use])) for j in range(len(KS))]
                    sd, gain = float(np.std([g[8][2] for g in use])), float(np.median([g[8][1] for g in use]))
                    by = {b: reach([float(np.mean([g[8][0][j] <= .05 for g in use if g[1] == b])) for j in range(len(KS))]) for b in SITES[site]["starts"]}
                    R.setdefault(site, {}).setdefault(f"{n} 基・{how}", {}).setdefault(f"{length} か月", {})[design] = {
                        "数えた予定": len(use), "数えられなかった予定": len(v) - len(use), "上がりごとの「言える」割合": rate, "k80 %": reach(rate), "始まりごとの k80 %": by, "比べられるか（何も無い時に鳴る割合が 10% 以下）": rate[0] <= NOISY, "散らばりからの k80 %": 100 * NORMAL * sd / gain, "始まりごとの、散らばりからの k80 %": {b: 100 * NORMAL * float(np.std([g[8][2] for g in use if g[1] == b])) / gain for b in SITES[site]["starts"]},
                        "入れた上がりが推定に出る割合（中央値）": gain, "何も入れない時の推定の平均と SD %": [100 * float(np.mean([g[8][2] for g in use])), 100 * sd], "使えた（風車・月）の割合": float(np.mean([g[9] for g in use]))}
    J = {"上がりのきざみ %": [100 * k for k in KS], "判定": verdict(R), "発電所ごと": R}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(J, f, ensure_ascii=False, indent=1, allow_nan=False)
    print(json.dumps(J["判定"], ensure_ascii=False, indent=1))


def side(one, four):
    """k80 の差（4 回 − 一斉）の、取りうる下と上の端。届かない（None）は「8% より大きい、どれかの値」で、100% などの数には置き換えない"""
    top, inf = 100 * KS[-1], float("inf")
    a, b = ((v, v) if v is not None else (top, inf) for v in (one, four))
    return b[0] - a[1], b[1] - a[0]


def three(S, low):
    """差の端の並び S が、全部 −0.3 以下（low）／全部 0.3 以上（low でない）か。1 つでも満たさないと決まれば False、決められなければ None"""
    line = 100 * BETTER
    yes = [hi <= -line + 1e-9 if low else lo >= line - 1e-9 for lo, hi in S]
    no = [lo > -line + 1e-9 if low else hi < line - 1e-9 for lo, hi in S]
    return False if any(no) else True if all(yes) else None


def verdict(R):
    """判定 1・2。どちらかの発電所が比べられない時と、8% に届かない k80 のために差が決められない時は None"""
    far = lambda v: 100.0 if v["k80 %"] is None else v["k80 %"]
    pick = {s: R[s][f"{SITES[s]['main']} 基・くじ"]["24 か月"] for s in ("Hill", "Pen")}
    fair = {s: v["一斉"]["比べられるか（何も無い時に鳴る割合が 10% 以下）"] for s, v in pick.items()}
    both = {s: fair[s] and v["4 回"]["比べられるか（何も無い時に鳴る割合が 10% 以下）"] for s, v in pick.items()}
    calm = {s: v["4 回"]["散らばりからの k80 %"] - v["一斉"]["散らばりからの k80 %"] for s, v in pick.items()}
    pair = {s: (v["一斉"]["k80 %"], v["4 回"]["k80 %"]) for s, v in pick.items()}
    gap = {s: None if None in p else p[1] - p[0] for s, p in pair.items()}
    one = {s: far(v["一斉"]) for s, v in pick.items()}
    every = [*(side(*p) for p in pair.values()), *((g, g) for g in calm.values())]
    return {"1. 4 回に分ける方が、一斉より小さい上がりを確かめられるか（k80 の差が、数えた値でも散らばりからの値でも −0.3 ポイント以下・2 か所とも）": three(every, True) if all(both.values()) else None,
            "1 の差（4 回 − 一斉・ポイント・数えた値）": gap, "1 の差（同・散らばりからの値）": calm, "_1 の反対（一斉の方が、どちらの値でも 2 か所とも 0.3 以上小さい）": three(every, False) if all(both.values()) else None, "_1 の境目（数えた値の差が −0.4〜−0.2）": {s: g is not None and -.4 <= g <= -.2 for s, g in gap.items()},
            "2. 一斉・24 か月で、2.2% の上がりが 8 割見えるか（2 か所とも）": all(v <= 100 * LIGHT + 1e-9 for v in one.values()) if all(fair.values()) else None, "2 の k80 %（8% を越える時は 100）": one, "_2 の境目（2.0〜2.4%）": {s: 2.0 <= v <= 2.4 for s, v in one.items()},
            "_比べられるか": {"一斉": fair, "一斉と 4 回": both}}


def agree(raw):
    """相手を「自分以外の全部」・段階 14 と同じ作業の外し方と風向き（丸めない）にすると、段階 14 の T13 の値に戻るか"""
    W = load("m193", "193_改修の済んだ群と途中の群.py")
    D = H.load(os.path.join(raw, "段階14", "配列2"), range(2016, 2023))
    ok = H.mask_works(D["ok"], {i: (a, str(np.datetime64(month(b) + 1, "D") - 1)) for i, (a, b) in W.works().items()})
    G.update(power=D["power"], ok=ok, dir=H.farm_direction(D["yaw"], D["ok"]), rated=2300.0, first="2016-01")
    old, i, bad = {int(r["W"]): r for r in csv.DictReader(open(os.path.join(raw, "段階14", "確かめ", "T13の改修.csv"), encoding="utf-8")) if r["turbine"] == "T13"}, H.T.index("T13"), 0
    for k in (3, 6, 9):
        m, n, e, f = guess(i, [j for j in range(21) if j != i], rows("2016-01", "2020-10", "2021-10"), rows("2016-01", "2021-10", month("2021-10") + k))
        v = e.sum() / f.sum() - 1
        same = m == int(old[k]["n_b"]) and len(n) == int(old[k]["n_e"]) and abs(v - float(old[k]["e"])) < 1e-9
        bad += not same
        print(f"T13・{k} か月：{100 * v:+.4f}%（段階 14：{100 * float(old[k]['e']):+.4f}%）", "同じ" if same else "違う")
    raise SystemExit(bool(bad))


if __name__ == "__main__":
    {"計算": compute, "判定": decide, "照合": agree}[sys.argv[1]](*sys.argv[2:])
