"""段階 68：Hill of Towie の翼の改修（AeroUp）で、2022 年の秋までに済んだ群 A（12 基）の出力は、途中だった群 B（6 基）に比べて 2022 年の冬に上がり、B も済んだ 2023 年の冬に戻るか。
  m(i | 相手の群, W)：風車 i の出力を、もう片方の群の全部の風車の出力と風向きから、基準の 12 か月で学んだ回帰（段階 14 からと同じ設定）で見込み、窓 W の（実際の合計 ÷ 見込みの合計）− 1
  群の差 D(W) ＝（A の m の平均 − B の m の平均）÷ 2。A が B に比べて上がれば正
  札の入れ替え：18 基を 12 基と 6 基に、でたらめに分け直して（本番 199 通り・変化の無い年 99 通り）、分け方ごとに当てはめも全部やり直した D を出し、実際の分け方以上になる割合（実際の分け方も数える）を p とする
  物差しの確かめ：T13 だけが 2021-09 に先に改修された時の上がりを、同じ形（相手は群 A・群 B）で出し、段階 14 の値と、T13 の変化の無い年の値と並べる
  札①1 基抜き＝風車を 1 基、数える側からも相手からも外して当てはめ直した D を、元の入れ替えの分布に当てた時の p ②東の 5 基なし＝残りの 13 基（8 基と 5 基）で、分け直しも当てはめも全部やり直す ③変化の無い年の幅＝実際の分け方の D が、変化の無い年のいちばん大きい値を越えない
  見えた＝判定 1・2 とも「はい」で、札が 1 つも付かない
  参考：作業がまだ始まっていない相手だけで測れる T05・T02・T01 の 30 日
最初は、相手を 1 基ずつにした組の値の平均で作った。改修より前の年の確かめで、T13 の上がりが +6.5% に膨らみ（遠い相手ほど大きい＝場所による風の違いが混じる）、段階 14 の +2.6% に戻らなかったので、本番を見る前に、この形に替えた
基準・窓は NULL（変化の記録の無い年）と REAL（本番）。本番は、取り決めの指紋を取ってから流す。取り決め＝`結果/段階68_改修の済んだ群と途中の群_取り決め_2026-12-20.md`
計算：.venv/bin/python -I 実験/193_改修の済んだ群と途中の群.py 計算 <配列2 のフォルダ> <変化の無い年|本番> <出力の CSV（まだ無いもの）> [前の出力の CSV＝同じ仕事の行はそのまま使い、足りない仕事だけ計算する]
判定：.venv/bin/python -I 実験/193_改修の済んだ群と途中の群.py 判定 <変化の無い年の CSV> <本番の CSV> <出力の JSON（まだ無いもの）>
"""
import csv
import importlib.util
import json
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
WORKS = os.path.join(HERE, "..", "参考", "段階14_HillOfTowie", "Hill_of_Towie_AeroUp_install_dates.csv")
A = ("T01", "T02", "T03", "T04", "T05", "T08", "T09", "T14", "T17", "T18", "T19", "T21")      # 2022-10-03 までに作業が終わった 12 基
B = ("T07", "T10", "T11", "T12", "T15", "T20")                            # 作業が 2022 年夏に始まり、2023-04〜05 に終わった 8 基から、T06（基準の年に 5 か月以上止まった）と T16（使える行が 1〜2 割）を除いた 6 基
EAST = ("T17", "T18", "T19", "T20", "T21")                                # 札：東にかたまった風車（A に 4 基・B に 1 基）
STILL = "T13"                                                             # 先に改修された 1 基（群には入れない）
EARLY = {"T05": "2022-07-23", "T02": "2022-07-29", "T01": "2022-08-02"}   # 参考：作業の終わった翌日
LEN, DAYS = 5, 30                                                         # 窓の月の数（10 月から 2 月）・参考の日数
SPLITS, SEED = {"本番": 200, "変化の無い年": 100}, 68                      # 分け方の数（0 番＝実際の分け方）・乱数
TEAMS = {"群": (A, B), "東なし": tuple(tuple(t for t in s if t not in EAST) for s in (A, B))}      # 18 基・東の 5 基を除いた 13 基
NULL = {"2016": ("2017-10", "2018-10"), "2017": ("2018-10", "2019-10"), "2018": ("2019-10", "2020-10"), "2019": ("2020-10", "2021-10"), "2020": ("2021-10",)}      # 基準＝その年の 7 月からの 12 か月。2021-10 の窓は、18 基（T13 は入らない）にとって改修の前
REAL = {"2021": ("2022-10", "2023-10")}
SURE, NEAR = .05, (.03, .10)                                              # 判定：片側 p・境目の帯（段階 61・62 と同じ）
SIZES = (.01, .015, .02, .03)                                             # 見分けられる大きさの表に並べる、群の差
DIFF = "窓 1 − 窓 2"
G = {}


# ---------- 計算 ----------
def works():
    with open(WORKS, encoding="utf-8") as f:
        return {H.T.index(r[0]): (r[1], r[2]) for r in list(csv.reader(f))[1:]}


def masked(ok, w):
    """群 A の作業の期間だけを外す。群 B は、作業の最初の日から最後の日までに 2022 年の冬が丸ごと入るので、外さない（作業中は止まっているので、その行は元から使えない）"""
    return H.mask_works(ok, {i: v for i, v in w.items() if H.T[i] in A})


def init(folder, last):
    os.environ["OMP_NUM_THREADS"] = "1"
    D = H.load(folder, range(2016, last + 1))
    G["dir"], G["power"], G["ok"] = H.farm_direction(D["yaw"], D["ok"]), D["power"], masked(D["ok"], works())


def months(first, n):
    c = np.datetime64(first, "M")
    return str(c.astype("datetime64[D]")), str((c + n).astype("datetime64[D]"))


def days(first, n):
    c = np.datetime64(first, "D")
    return str(c), str(c + n)


def cut(v):
    """(始まりの日, 終わりの日の翌日) → 行の範囲"""
    return slice(H.slot(v[0]), H.slot(v[1]))


def unstarted(w, t, end):
    """窓の終わりの日（翌日の形）まで、作業が始まっていない風車（T13 は入れない）"""
    return tuple(H.T[j] for j, (a, _) in sorted(w.items()) if H.T[j] not in (t, STILL) and np.datetime64(a) >= np.datetime64(end))


def splits(kind, which):
    """[(大きい側, 小さい側)…]。0 番は実際の分け方。どれも違う分け方"""
    a0, b0 = TEAMS[kind]
    g, U, out = np.random.default_rng(SEED), sorted(a0 + b0), [(a0, b0)]
    while len(out) < SPLITS[which]:
        p = [str(t) for t in g.permutation(U)]
        a = tuple(sorted(p[:len(a0)]))
        if a not in [v[0] for v in out]:
            out.append((a, tuple(sorted(p[len(a0):]))))
    return out


def jobs(which, w):
    """[(種類, 分け方, 組, i, 相手, 基準の範囲, [(窓の名前, 窓の範囲)…])…]"""
    S, out = {"変化の無い年": NULL, "本番": REAL}[which], []
    for y, wins in S.items():
        both = [(v, months(v, LEN)) for v in wins]
        add = lambda kind, n, a, b: [(kind, str(n), y, i, b if i in a else a, months(y + "-07", 12), both) for i in (*a, *b)]
        for kind in TEAMS:
            out += [j for n, (a, b) in enumerate(splits(kind, which)) for j in add(kind, n, a, b)]
        if which == "本番":                                                # 実際の分け方で、風車 1 基を、数える側からも相手からも外す
            out += [j for t in (*A, *B) for j in add("抜き", t, *(tuple(u for u in s if u != t) for s in (A, B)))]
    if which == "変化の無い年":
        out += [("T13", k, y, STILL, s, months(y + "-07", 12), [(v, months(v, LEN)) for v in wins]) for y, wins in S.items() for k, s in (("A", A), ("B", B))]      # 窓 2021-10 が T13 の改修の後・ほかは変化の無い年
    for t, first in EARLY.items():
        far = unstarted(w, t, days(first, DAYS)[1])
        for y in (range(2017, 2022) if which == "変化の無い年" else (2022,)):      # 同じ暦の日・同じ相手で、前の年も並べる
            out.append(("早い 3 基", "0", str(y - 1), t, far, months(f"{y - 1}-07", 12), [(str(y), days(f"{y}{first[4:]}", DAYS))]))
    return out


def rise(power, ok, direction, i, refs, base, windows):
    """風車 i の m。相手の半分以上が使える行だけ（段階 14 の部品と同じ決まり）。返り値＝（基準の行の数, [(窓の行の数, m)…]）。行が足りなければ m は NaN"""
    from sklearn.ensemble import HistGradientBoostingRegressor

    def rows(s):
        ref = np.where(ok[s][:, refs], power[s][:, refs], np.nan)
        use = ok[s][:, i] & (np.isfinite(ref).sum(1) >= max(1, (len(refs) + 1) // 2)) & np.isfinite(direction[s])
        r, ref = np.deg2rad(direction[s][use]), ref[use]
        return np.column_stack([ref, np.sin(r), np.cos(r), np.nanmedian(ref, 1) if len(ref) else np.zeros(0)]), power[s][use, i].astype(float)
    x, y = rows(base)
    W = [rows(w) for w in windows]
    if len(y) < H.MIN_ROWS:
        return len(y), [(len(b), np.nan) for _, b in W]
    f = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, min_samples_leaf=40, l2_regularization=1.0, early_stopping=False, random_state=0).fit(x, y)
    return len(y), [(len(b), float(b.sum() / f.predict(a).sum() - 1) if len(b) >= H.MIN_ROWS else np.nan) for a, b in W]


def one(job):
    kind, n, y, i, refs, base, wins = job
    k, v = rise(G["power"], G["ok"], G["dir"], H.T.index(i), [H.T.index(j) for j in refs], cut(base), [cut(w) for _, w in wins])
    return [(kind, n, y, name, i, " ".join(refs), k, m, e) for (name, _), (m, e) in zip(wins, v, strict=True)]


def kept(J, old):
    """前の出力 old の行のうち、仕事 J の行（種類・分け方・組・窓・i・相手が同じ）と、まだ無い仕事"""
    have = {tuple(r[:6]): tuple(r) for r in old.itertuples(index=False)}
    keys = [[(j[0], j[1], j[2], w, j[3], " ".join(j[4])) for w, _ in j[6]] for j in J]
    return [have[k] for ks in keys if all(k in have for k in ks) for k in ks], [j for j, ks in zip(J, keys) if not all(k in have for k in ks)]


def compute(folder, which, out, before=None):
    if os.path.exists(out):
        raise SystemExit(f"止める：出力が既にある {out}")
    J, keep = jobs(which, works()), []
    if before:
        keep, J = kept(J, pd.read_csv(before, float_precision="round_trip", dtype={"分け方": str, "組": str, "窓": str}))
    last = max(int(w[1][:4]) for job in J for _, w in job[6])
    with get_context("spawn").Pool(6, init, (folder, last)) as p:
        R = keep + [r for v in p.imap_unordered(one, J, chunksize=4) for r in v]
    pd.DataFrame(R, columns=["種類", "分け方", "組", "窓", "i", "相手", "基準の行", "窓の行", "m"]).sort_values(["種類", "組", "窓", "分け方", "i"]).to_csv(out, index=False)
    print(which, "当てはめ", len(J), "・前の出力から使った行", len(keep), "・行", len(R), "・値の無いもの", sum(np.isnan(r[-1]) for r in R), flush=True)


# ---------- 判定 ----------
def same_as(q, which):
    """表の行が、決めた仕事と過不足なく 1 つずつか・相手の顔ぶれも同じか・群の値が全部あるか"""
    want = {(k, n, y, w, i, " ".join(r)) for k, n, y, i, r, _, ws in jobs(which, works()) for w, _ in ws}
    got = list(zip(*(q[c] for c in ("種類", "分け方", "組", "窓", "i", "相手"))))
    if len(got) != len(set(got)) or set(got) != want or not np.isfinite(q.loc[q["種類"] != "早い 3 基", "m"]).all():
        raise SystemExit(f"止める：{which} の表に、欠け・重なり・知らない行・値の無い行がある（違う組 {len(set(got) ^ want)}）")


def tables(q, kind, y, wins):
    """{窓: 分け方 × 風車（実際の分け方の順）の m}。窓が 2 つなら、その差も"""
    z = q[(q["種類"] == kind) & (q["組"] == y)].assign(分け方=lambda v: v["分け方"].astype(int))
    W = {w: z[z["窓"] == w].pivot(index="分け方", columns="i", values="m").sort_index()[list(sum(TEAMS[kind], ()))].to_numpy(float) for w in wins}
    return {**W, DIFF: W[wins[0]] - W[wins[1]]} if len(wins) == 2 else W


def side(S):
    """分け方 S × 風車の、群の平均を取る重み（大きい側は ＋1 ÷ 数・小さい側は −1 ÷ 数）"""
    return np.array([[1 / len(a) if t in a else -1 / len(b) for t in (*S[0][0], *S[0][1])] for a, b in S])


def part(D):
    """片側 p：実際の分け方（0 番）以上になる割合（実際の分け方も数える）"""
    return float((D >= D[0] - 1e-12).mean())


def spread(M, S):
    """分け方ごとの D"""
    return (M * side(S)).sum(1) / 2


def cell(M, S):
    D = spread(M, S)
    return {"D %": 100 * float(D[0]), "片側 p": part(D), "入れ替えた時の 95% 点 %": 100 * float(np.quantile(D, .95))}


def found(M, S):
    """本当の A（分け方を 1 つずつ）と差 d ごとの、片側 p が SURE 以下になるか（差 × 分け方）"""
    D, true = spread(M, S), np.array([[t in a for t in (*S[0][0], *S[0][1])] for a, _ in S], float)
    more = true @ side(S).T                                               # 本当の A（行）× 分け方（列）
    return np.array([[((D + d * more[t]) >= D[t] + d * more[t, t] - 1e-12).mean() <= SURE for t in range(len(S))] for d in SIZES])


def twice(W, S):
    """同じ「本当の A」で、判定 1（窓 1）と 2（窓 1 − 窓 2）が両方「はい」になる割合。差 d は窓 1 だけに入る"""
    a, b = found(list(W.values())[0], S), found(W[DIFF], S)
    return {f"{100 * d:g}%": float(x.mean()) for d, x in zip(SIZES, a & b)}


def power(M, S):
    """本当に差 d がある時に、片側 p が SURE 以下になる割合。分け方を 1 つずつ「本当の A」とみなす。本当の A が d だけ上がると、別の分け方 e の D には d ×（e の大きい側にいる本当の A の割合 − 小さい側の割合）が足される（相手の重みが同じ、という近似。`実験/195` で確かめる）"""
    return {f"{100 * d:g}%": float(x.mean()) for d, x in zip(SIZES, found(M, S))}


def widest(null):
    """札 ③ の線：変化の無い年の、実際の分け方の D のいちばん大きい値 %。[窓 1 と同じ離れ方（基準の終わりから 3 か月後）の窓の中で, 窓どうしの差の中で]"""
    return [max(v["群"][w]["D %"] for y, v in null.items() for w in v["群"] if w == f"{int(y) + 1}-10"), max(v["群"][DIFF]["D %"] for v in null.values() if DIFF in v["群"])]


def tags(main, flips, east, line):
    """札が付くか。①1 基抜きで、判定 1・2 のどちらかの答えが変わる風車が 1 基でもある ②東なしで、判定 1・2 のどちらかが「いいえ」 ③窓 1 の D か、窓どうしの差の D が、変化の無い年のいちばん大きい値を越えない"""
    return [any(flips), not all(answers(east)), not (main[0]["D %"] > line[0] and main[2]["D %"] > line[1])]


def visible(ans, tag):
    """見えた：判定 1・2 とも「はい」で、札が 1 つも付かない"""
    return bool(ans[2] and not any(tag))


def left(q, t, wins):
    """1 基抜き：風車 t を、数える側からも相手からも外して当てはめ直した D（窓 1・窓 2・差）"""
    z = q[(q["種類"] == "抜き") & (q["分け方"] == t)]
    d = [float(x.loc[x["i"].isin(A), "m"].mean() - x.loc[x["i"].isin(B), "m"].mean()) / 2 for x in (z[z["窓"] == w] for w in wins)]
    return [*d, d[0] - d[1]]


def answers(v):
    """判定 1（窓 1 の群の差）・2（窓 1 − 窓 2）・両方。v＝窓の順の cell"""
    x = [bool(v[0]["片側 p"] <= SURE), bool(v[2]["片側 p"] <= SURE)]
    return [*x, all(x)]


def edges(v):
    """境目の帯に入るか（判定 1・2 の片側 p）"""
    return [bool(NEAR[0] <= v[k]["片側 p"] <= NEAR[1]) for k in (0, 2)]


def early(q):
    """参考：作業がまだ始まっていない相手だけで見込んだ、3 基の 30 日の上がり %"""
    return {t: {w: {"上がり %": None if np.isnan(m) else 100 * float(m), "相手": r, "窓の行": int(n)} for w, m, r, n in zip(x["窓"], x["m"], x["相手"], x["窓の行"])} for t, x in q[q["種類"] == "早い 3 基"].sort_values("窓").groupby("i")}


def decide(null, real, out):
    P = {k: pd.read_csv(f, float_precision="round_trip", dtype={"分け方": str, "組": str, "窓": str}) for k, f in (("変化の無い年", null), ("本番", real))}
    for k, q in P.items():
        same_as(q, k)
    S = {(k, w): splits(k, w) for k in TEAMS for w in SPLITS}
    full = lambda M, s: {**cell(M, s), "見分けられる割合": power(M, s)}
    both = lambda q, kind, w, y, wins: {k: full(M, S[kind, w]) for k, M in tables(q, kind, y, wins).items()}
    R = {"変化の無い年": {y: {kind: both(P["変化の無い年"], kind, "変化の無い年", y, wins) for kind in TEAMS} for y, wins in NULL.items()}}
    R["変化の無い年：判定 1・2 が両方「はい」になる割合"] = {y: {kind: twice(tables(P["変化の無い年"], kind, y, wins), S[kind, "変化の無い年"]) for kind in TEAMS} for y, wins in NULL.items() if len(wins) == 2}
    x = P["変化の無い年"][P["変化の無い年"]["種類"] == "T13"]
    R["物差しの確かめ：T13 の上がり %（窓 2021-10 が改修の後・ほかは変化の無い年）"] = {f"基準 {y}-07・窓 {w}": {f"相手が群 {k}": 100 * float(m) for k, m in zip(z["分け方"], z["m"])} for (y, w), z in x.sort_values("分け方").groupby(["組", "窓"])}
    q, ((y, wins),) = P["本番"], REAL.items()
    W, east = tables(q, "群", y, wins), [cell(M, S["東なし", "本番"]) for M in tables(q, "東なし", y, wins).values()]
    main = [cell(M, S["群", "本番"]) for M in W.values()]
    ans, D = answers(main), [spread(M, S["群", "本番"]) for M in W.values()]
    drop = {}
    for t in (*A, *B):
        d = left(q, t, wins)
        drop[t] = {"D %": [100 * v for v in d], "片側 p": [part(np.r_[v, u[1:]]) for v, u in zip(d, D)]}
    real0 = q[(q["種類"] == "群") & (q["分け方"] == "0")]
    R["本番"] = {**dict(zip(W, main)), "風車ごとの m %（相手はもう片方の群）": {w: {t: 100 * float(m) for t, m in zip((*A, *B), W[w][0])} for w in wins}, "風車ごとの窓の行": {w: dict(zip(z["i"], map(int, z["窓の行"]))) for w, z in real0.sort_values("i").groupby("窓")}, "1 基抜き（窓 1・窓 2・差）": drop}
    flip = lambda k: [t for t, v in sorted(drop.items()) if (v["片側 p"][k] <= SURE) != (main[k]["片側 p"] <= SURE)]
    flips, line = [flip(0), flip(2)], widest(R["変化の無い年"])
    tag = tags(main, flips, east, line)
    R["判定"] = {"見えた（1・2 とも「はい」で、札が 1 つも付かない）": visible(ans, tag), "札が付くか（①1 基・②東なし・③変化の無い年の幅）": tag, "_札 ③ の線（窓 1・差の D %）": line, "1. 2022 年の冬、済んだ群 A は、途中の群 B に比べて上がったか（片側 p 0.05 以下）": ans[0], "2. B も済んだ 2023 年の冬に、その差は縮んだか（同）": ans[1], "_両方（改修の時期と合う形）": ans[2], "_境目（1・2）": edges(main),
                 "_1 基抜きで答えが変わる風車（1・2）": flips, "_東の 5 基を数えない時": {"答え（1・2・両方）": answers(east), **dict(zip(W, east))}}
    R["参考：作業が始まっていない相手だけで見込んだ 3 基（30 日）"] = {k: early(v) for k, v in P.items()}
    with open(out, "x", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, allow_nan=False)
    print("書いた", out)


if __name__ == "__main__":
    {"計算": compute, "判定": decide}[sys.argv[1]](*sys.argv[2:])
